"""
AWDL Standard Library - Router Agent (RL-Enhanced via Agent Lightning)

This module provides an RL-based Router Agent implementation for AWDL workflows,
operating as a Markov Decision Process (MDP) step.
"""

import json
import logging
import socket
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

# Set up logging
logger = logging.getLogger(__name__)

# Constants for UNIX Domain Socket (Linux/WSL2 specific)
AGENT_LIGHTNING_SOCKET_PATH = "/tmp/agent_lightning_router.sock"

@dataclass
class RouterAgent:
    """
    RL-Enhanced Router Agent.
    
    This agent extracts state features from the query and communicates with
    the Agent Lightning RL daemon via UNIX sockets to sample an action (route).
    
    Inputs:
        query: The query to analyze and route
        routes: Available route options
        
    Outputs:
        selected_route: The chosen route for the query
    """
    
    model: str = "agent-lightning-policy-v1"
    socket_path: str = AGENT_LIGHTNING_SOCKET_PATH
    
    def _extract_state(self, query: str, routes: List[str]) -> List[float]:
        """
        [MATH] s_t = \phi(q_t) \oplus M_t
        Extract state features for the RL environment.
        In a production environment, this should call a local embedding model.
        """
        # Placeholder for text embedding extraction (e.g., via sentence-transformers)
        # Using a dummy dense vector for compilation and demonstration
        logger.debug("Extracting features for query: %s", query)
        dummy_embedding = [0.0] * 768  
        
        # Encode routes availability into the state
        route_features = [float(len(routes)), float(len(query))]
        
        # Final state vector s_t
        state_vector = dummy_embedding + route_features
        return state_vector

    def _query_rl_policy(self, state: List[float], valid_actions_count: int) -> int:
        """
        Communicate with the Agent Lightning daemon via AF_UNIX socket.
        Sends state s_t, returns action a_t.
        """
        try:
            # Enforce Linux/UNIX AF_UNIX socket requirement
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.connect(self.socket_path)
                
                payload = {
                    "type": "inference_step",
                    "state": state,
                    "action_space_size": valid_actions_count
                }
                
                # Send state s_t
                client.sendall(json.dumps(payload).encode('utf-8'))
                
                # Receive action a_t
                response_data = client.recv(4096)
                response = json.loads(response_data.decode('utf-8'))
                
                if "action" not in response:
                    raise ValueError(f"Invalid response from Agent Lightning: {response}")
                    
                return int(response["action"])
                
        except (FileNotFoundError, ConnectionRefusedError) as e:
            logger.error(f"Agent Lightning daemon not reachable at {self.socket_path}: {e}")
            logger.warning("Falling back to rule-based default routing.")
            return 0 # Fallback action

    def execute(
        self,
        query: str,
        routes: List[str],
    ) -> Dict[str, Any]:
        """
        Execute the router agent using RL MDP mapping.
        
        Args:
            query: The query to route
            routes: List of available routes
            
        Returns:
            Dictionary with 'selected_route' key
        """
        if not routes:
            return {"selected_route": "default"}
            
        # Fallback to rule-based if only one route exists (no decision needed)
        if len(routes) == 1:
            return {"selected_route": routes[0]}
            
        # Step 1: Extract State (s_t)
        state_vector = self._extract_state(query, routes)
        
        # Step 2: Sample Action (a_t \in A) from RL Policy
        action_idx = self._query_rl_policy(state_vector, len(routes))
        
        # Step 3: Map Action back to Route
        # Ensuring safe bounds for a_t
        safe_action_idx = max(0, min(action_idx, len(routes) - 1))
        selected_route = routes[safe_action_idx]
        
        logger.info(f"RL Policy selected action {safe_action_idx} -> Route: {selected_route}")
        
        # Note: The reward r_t is collected asynchronously after downstream execution
        # and should be fed back to Agent Lightning via a separate /reward endpoint or socket call.
        
        return {"selected_route": selected_route}
    
    @classmethod
    def create(cls, config: Optional[Dict[str, Any]] = None) -> "RouterAgent":
        """
        Create a router agent with configuration.
        
        Args:
            config: Optional configuration dictionary
            
        Returns:
            Configured RouterAgent instance
        """
        config = config or {}
        return cls(
            model=config.get("model", "agent-lightning-policy-v1"),
            socket_path=config.get("socket_path", AGENT_LIGHTNING_SOCKET_PATH)
        )