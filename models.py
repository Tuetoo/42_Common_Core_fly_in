"""
Core data models for the drone map simulation.
This module defines the fundamental data structures used in the simulation,
including zones, connections, drones, and the map graph itself. It also
contains path-finding and simulation logic.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
import heapq


class MapError(Exception):
    """Base exception for map-related errors."""
    pass


class InvalidZoneError(MapError):
    """Raised when a zone definition or operation is invalid."""
    pass


class InvalidConnectionError(MapError):
    """Raised when a connection definition or operation is invalid."""
    pass


class DroneError(MapError):
    """Raised when a drone-related error occurs."""
    pass


class ZoneType(Enum):
    """Enumeration of supported zone types."""
    normal = "normal"
    restricted = "restricted"
    priority = "priority"
    blocked = "blocked"


@dataclass
class Zone:
    """Represent a zone in the map where drones may be located."""
    name: str
    x: int
    y: int
    color: Optional[str]
    max_drones: int = 1
    zone_type: ZoneType = ZoneType.normal
    drones_present: list[Drone] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Validate zone attributes after initialization."""
        if self.max_drones is not None and self.max_drones <= 0:
            raise InvalidZoneError(
                f"Zone '{self.name}' max_drones must be positive integer")

    def add_drone(self, drone: Drone) -> None:
        """
        Add a drone to this zone.
        Raises:
            InvalidZoneError: If the zone capacity is exceeded.
        """
        if (self.max_drones is not None and
                len(self.drones_present) >= self.max_drones):
            raise InvalidZoneError(f"Zone '{self.name}' capacity exceeded")
        self.drones_present.append(drone)
        drone.current_zone = self

    def remove_drone(self, drone: Drone) -> None:
        """
        Remove a drone from this zone.
        Raises:
            InvalidZoneError: If the drone is not present in the zone.
        """
        try:
            self.drones_present.remove(drone)
            drone.current_zone = None
        except ValueError:
            raise InvalidZoneError(
                f"Drone {drone.id} not found in Zone '{self.name}'")


class DroneStatus(Enum):
    """Enumeration of drone execution states."""
    idle = "idle"
    moving = "moving"
    arrived = "arrived"
    waiting = "waiting"


class ActionType(Enum):
    """Enumeration of actions a drone can perform during simulation."""
    move = "move"
    enter_connection = "enter_connection"
    arrive = "arrive"
    arrive_final = "arrive_final"


@dataclass
class Drone:
    """Represent a drone navigating through the map."""
    id: str
    current_zone: Optional[Zone] = None
    path: dict[int, tuple[Zone | Connection, ActionType]] = field(
        default_factory=dict)
    status: DroneStatus = DroneStatus.idle
    current_step: int = 0


@dataclass
class Connection:
    """Represent a bidirectional connection between two zones."""
    from_zone: Zone
    to_zone: Zone
    max_links: int = 1
    drones_on_link: list[Drone] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Validate connection attributes after initialization."""
        if self.max_links is not None and self.max_links <= 0:
            raise InvalidConnectionError(
                f"Connection '{self.from_zone.name}-{self.to_zone.name}' "
                "max_links must be positive integer")

    def add_drone(self, drone: Drone) -> None:
        """
        Add a drone to this connection, enforcing capacity constraints.
        """
        if (self.max_links is not None
                and len(self.drones_on_link) >= self.max_links):
            raise MapError("Connection "
                           f"{self.from_zone.name}-{self.to_zone.name}:"
                           " capacity exceeded")
        self.drones_on_link.append(drone)

    def remove_drone(self, drone: Drone) -> None:
        """
        Remove a drone from this connection if present.
        """
        if drone in self.drones_on_link:
            self.drones_on_link.remove(drone)


@dataclass
class Map:
    """Represent the full simulation map and execution state."""
    zones: list[Zone] = field(default_factory=list)
    connections: list[Connection] = field(default_factory=list)
    drones: list[Drone] = field(default_factory=list)
    current_turn: int = 0

    def find_zone(self, name: str) -> Optional[Zone]:
        """
        Find a zone by name.
        Returns:
            The matching Zone, or None if not found.
        """
        for zone in self.zones:
            if zone.name == name:
                return zone
        return None

    def find_connection(self, from_zone: Zone,
                        to_zone: Zone) -> Optional[Connection]:
        """
        Find a connection between two zones.
        Returns:
            The Connection if found, otherwise None.
        """
        for conn in self.connections:
            if ((conn.from_zone == from_zone and conn.to_zone == to_zone) or
                    (conn.from_zone == to_zone and conn.to_zone == from_zone)):
                return conn
        return None

    def neighbors(self, zone: Zone) -> list[Zone]:
        """
        Return all non-blocked neighboring zones.
        Args:
            zone: Zone whose neighbors are requested.
        Returns:
            A list of reachable neighboring zones.
        """
        result = []
        for conn in self.connections:
            if (conn.from_zone == zone and conn.to_zone.zone_type
                    != ZoneType.blocked):
                result.append(conn.to_zone)
            elif (conn.to_zone == zone and conn.from_zone.zone_type
                  != ZoneType.blocked):
                result.append(conn.from_zone)
        return result

    def zone_cost(self, zone: Zone) -> int:
        """
        Return traversal cost for a zone.
        Restricted zones cost more than normal zones.
        """
        if zone.zone_type == ZoneType.restricted:
            return 2
        else:
            return 1

    def priority_cost(self, zone: Zone) -> int:
        """
        Return priority cost for a zone.
        Priority zones reduce the priority cost.
        """
        if zone.zone_type == ZoneType.priority:
            return 0
        else:
            return 1

    def is_reachable(self, start: Zone, goal: Zone) -> bool:
        """
        Determine whether the goal zone is reachable from the start zone.
        """
        visited: set[str] = set()
        queue = [start]
        while queue:
            current = queue.pop(0)
            if current == goal:
                return True
            visited.add(current.name)
            for nb in self.neighbors(current):
                if nb.name not in visited:
                    queue.append(nb)
        return False

    def check_connected(self, start: Zone) -> bool:
        """
        Check if the map is fully connected starting from a given zone.
        This function uses BFS (Breadth-First Search) to traverse all zones
        reachable from the `start` zone. If all zones in the map can be
        reached, the map is considered fully connected.
        Args:
            start (Zone): The starting zone for the connectivity check.
        Returns:
            bool: True if all zones are reachable from `start`,
                False if there are any zones that cannot be reached.
        Notes:
            - BFS is implemented using a simple list as a queue.
            - The `visited` set keeps track of visited zones to prevent loops.
            - If the map has no zones, it is considered trivially connected.
        """
        if not self.zones:
            return True
        visited: set[str] = set()
        queue = [start]
        while queue:
            current = queue.pop(0)
            if current.name in visited:
                continue
            visited.add(current.name)
            for conn in self.connections:
                if conn.from_zone == current:
                    nb = conn.to_zone
                elif conn.to_zone == current:
                    nb = conn.from_zone
                else:
                    continue
                if nb.name not in visited and nb not in queue:
                    queue.append(nb)
        return len(visited) == len(self.zones)

    def find_shortest_path_zones(self, start: Zone, goal: Zone) -> list[Zone]:
        """
        Compute the lowest-cost path between two zones.
        This method uses a Dijkstra-style search over the zone graph,
        where each zone traversal contributes a cost based on its
        zone type. In addition to traversal cost, priority zones are
        favored by tracking a secondary priority cost that is used
        as a tie-breaker.
        Blocked zones are excluded implicitly by the neighbor lookup.
        Args:
            start: The starting zone.
            goal: The destination zone.
        Returns:
            A list of zones representing the shortest path from
            start to goal (inclusive). If no valid path exists,
            an empty list is returned.
        """
        pq: list[tuple[int, int, int, Zone, list[Zone]]] = []
        counter: int = 0
        heapq.heappush(pq, (0, 0, counter, start, [start]))
        best: dict[str, tuple[int, int]] = {start.name: (0, 0)}

        while pq:
            cost, prio_cost, _, current, path = heapq.heappop(pq)
            if current == goal:
                return path

            best_cost, best_prio = best.get(current.name,
                                            (float("inf"), float("inf")))
            if (cost, prio_cost) > (best_cost, best_prio):
                continue

            for neighbor in self.neighbors(current):
                new_cost = cost + self.zone_cost(neighbor)
                new_prio_cost = prio_cost + self.priority_cost(neighbor)

                old = best.get(neighbor.name)
                if old is None or (new_cost, new_prio_cost) < old:
                    best[neighbor.name] = (new_cost, new_prio_cost)
                    counter += 1
                    heapq.heappush(
                        pq, (new_cost, new_prio_cost, counter, neighbor,
                             path + [neighbor]))
        return []

    def build_indexed_path(self, zone_path:
                           list[Zone]) -> dict[int, tuple[Zone | Connection,
                                                          ActionType]]:
        """
        Convert a zone path into a step-indexed action sequence.
        This method translates a list of zones into a dictionary that
        maps discrete simulation steps to movement actions. Each step
        represents exactly one simulation turn.
        Normal zones require a single step to enter, while restricted
        zones require two steps: one to enter the connecting link and
        another to arrive in the zone.
        The final zone is always marked with an ``arrive_final`` action.
        Build indexed path dictionary
        For normal zones:
          Turn 0: (zone1, 'move')
          Turn 1: (zone2, 'move')
        For restricted zones (need 2 turns):
          Turn 0: (connection, 'enter_connection')
          Turn 1: (zone, 'arrive')
          Turn 2: can move to next
        Args:
            zone_path: An ordered list of zones representing a valid
                path through the map.
        Raises:
            MapError: If a required connection between two consecutive
                zones does not exist.
        Returns:
            A dictionary mapping step indices to tuples of
            ``(Zone or Connection, ActionType)`` describing the action
            performed at each simulation step.
        """
        if not zone_path:
            return {}
        indexed_path: dict[int, tuple[Zone | Connection, ActionType]] = {}
        step = 0

        for i in range(len(zone_path) - 1):
            current = zone_path[i]
            next_zone = zone_path[i + 1]
            conn = self.find_connection(current, next_zone)
            if conn is None:
                raise MapError(f"No connection between {current.name} and"
                               f" {next_zone.name}")

            is_final = (i == len(zone_path) - 2)

            if next_zone.zone_type == ZoneType.restricted:
                indexed_path[step] = (conn, ActionType.enter_connection)
                step += 1
                if is_final:
                    indexed_path[step] = (next_zone, ActionType.arrive_final)
                else:
                    indexed_path[step] = (next_zone, ActionType.arrive)
                step += 1
            else:
                if is_final:
                    indexed_path[step] = (next_zone, ActionType.arrive_final)
                else:
                    indexed_path[step] = (next_zone, ActionType.move)
                step += 1
        return indexed_path

    def assign_paths(self, start: Zone, goal: Zone) -> None:
        """
        Assign the same shortest path to all drones.
        This method performs the following steps:
        1. Finds the lowest-cost path from start to goal using Dijkstra-style
        search. Blocked zones are automatically excluded, and priority zones
        are considered as lower-cost for tie-breaking.
        2. Converts the path into a step-indexed action sequence, where each
        step represents a simulation turn.
        - Normal zones correspond to ActionType.move or ActionType.arrive_final
        - Restricted zones require two steps: entering the connection, then
        arrivingin the zone.
        3. Assigns the same path to all drones:
        - drone.status is initialized to idle
        - drone.current_step is set to 0
        Zone and connection capacity constraints are automatically enforced
        during simulation by the batch scheduler in simulate_turn().
        Args:
            start (Zone): The starting zone for all drones.
            goal (Zone): The destination zone for all drones.
        Raises:
            MapError: If no valid path exists from start to goal.
        """
        zone_path = self.find_shortest_path_zones(start, goal)
        if not zone_path:
            raise MapError("No valid path found from start to goal")

        path_str = " → ".join([z.name for z in zone_path])
        cost = sum(self.zone_cost(zone) for zone in zone_path[1:])
        print(f"[Path Planning] Shortest path (cost={cost}): {path_str}")

        indexed_path = self.build_indexed_path(zone_path)

        for drone in self.drones:
            drone.path = indexed_path.copy()
            drone.status = DroneStatus.idle
            drone.current_step = 0

        # for drone in self.drones:
        #     if drone.status != DroneStatus.arrived:
        #         current_pos = drone.current_zone
        #         zone_path = self.find_shortest_path_zones(current_pos, goal)
        #         indexed_path = self.build_indexed_path(zone_path)
        #         drone.path = indexed_path
        #         drone.current_step = 0

    # def find_all_paths(self, start: Zone, goal: Zone,
    #                    max_paths: int = 10000) -> list[list[Zone]]:
    #     """
    #     Find all valid paths between two zones.
    #     This method performs a depth-first search (DFS) to enumerate
    #     all simple paths (paths without cycles) from the start zone
    #     to the goal zone. Each path is assigned a traversal cost based
    #     on zone costs, and results are returned sorted by total cost.
    #     To prevent excessive computation, the search is capped by
    #     ``max_paths``.
    #     Args:
    #         start: The starting zone.
    #         goal: The destination zone.
    #         max_paths: Maximum number of paths to explore before
    #             terminating the search.
    #     Returns:
    #         A list of zone paths sorted by ascending traversal cost.
    #         Each path is represented as a list of zones.
    #     """
    #     all_paths: list[tuple[int, list[Zone]]] = []

    #     def dfs(current: Zone, goal: Zone, visited: set[str],
    #             path: list[Zone], cost: int) -> None:
    #         """
    #         Recursively explore all simple paths using depth-first search.
    #         Args:
    #             current: The current zone being explored.
    #             goal: The target destination zone.
    #             visited: Set of zone names already visited in this path.
    #             path: The current path being constructed.
    #             cost: Accumulated traversal cost of the path.
    #         """
    #         if len(all_paths) >= max_paths:
    #             return
    #         if current == goal:
    #             all_paths.append((cost, path.copy()))
    #             return

    #         neighbors = self.neighbors(current)

    #         for neighbor in neighbors:
    #             if neighbor.name not in visited:
    #                 visited.add(neighbor.name)
    #                 path.append(neighbor)
    #                 new_cost = cost + self.zone_cost(neighbor)
    #                 dfs(neighbor, goal, visited, path, new_cost)
    #                 path.pop()
    #                 visited.remove(neighbor.name)
    #     visited: set[str] = {start.name}
    #     path: list[Zone] = [start]
    #     dfs(start, goal, visited, path, 0)
    #     all_paths.sort(key=lambda x: x[0])
    #     return [path for cost, path in all_paths]

    # def assign_paths(self, start: Zone, goal: Zone) -> None:
    #     """
    #     Assign the lowest-cost path to all drones using exhaustive search.
    #     All drones will start moving on turn 1 simultaneously.
    #     Capacity constraints are enforced by simulate_turn().
    #     Args:
    #         start: Starting zone for all drones.
    #         goal: Destination zone for all drones.
    #     Raises:
    #         MapError: If no valid path exists between start and goal.
    #     """
    #     all_paths = self.find_all_paths(start, goal, max_paths=10000)
    #     if not all_paths:
    #         raise MapError("No valid path found from start to goal")
    #     print(f"[Path Planning] Found {len(all_paths)} valid paths")
    #     zone_path = all_paths[0]
    #     if not zone_path:
    #         raise MapError("No valid path found from start to goal")

    #     path_str = " → ".join([z.name for z in zone_path])
    #     cost = sum(self.zone_cost(zone) for zone in zone_path[1:])
    #     print(f"[Path Planning] Shortest path (cost={cost}): {path_str}")
    #     print("All drones will start simultaneously on turn 1")
    #     print(f"Expected completion: {cost} turns (capacity-limited)")
    #     indexed_path = self.build_indexed_path(zone_path)
    #     for drone in self.drones:
    #         drone.path = indexed_path.copy()
    #         drone.status = DroneStatus.idle
    #         drone.current_step = 0

    def get_movement_output(self, drone: Drone, element: Zone | Connection,
                            action: ActionType) -> str:
        """
        Generate a textual representation of a drone movement.
        This output is used to log or display the action performed by a drone
        during a simulation turn.
        Args:
            drone: The drone performing the action.
            element: The zone or connection involved in the action.
            action: The type of action being executed.
        Returns:
            A formatted movement string, or an empty string if no output
            should be produced.
        """
        if action == ActionType.move:
            zone = element
            assert isinstance(zone, Zone)
            return f"{drone.id}-{zone.name}"
        elif action == ActionType.enter_connection:
            conn = element
            assert isinstance(conn, Connection)
            from_name = drone.current_zone.name if drone.current_zone else\
                conn.from_zone.name
            to_name = conn.to_zone.name
            return f"{drone.id}-{from_name}-{to_name}"
        elif action == ActionType.arrive:
            zone = element
            assert isinstance(zone, Zone)
            return f"{drone.id}-{zone.name}"
        elif action == ActionType.arrive_final:
            zone = element
            assert isinstance(zone, Zone)
            return f"{drone.id}-{zone.name}"
        return ""

    def execute_movement(self, drone: Drone, element: Zone | Connection,
                         action: ActionType) -> None:
        """
        Apply a movement action to the simulation state.
        This method updates the drone's position and status according to
        the specified action. It also manages zone occupancy and connection
        occupancy, enforcing connection capacity constraints when a drone
        moves between zones or enters a connection.
        Depending on the action:
        - move: the drone moves from its current zone to another zone,
        temporarily occupying the corresponding connection.
        - enter_connection: the drone leaves its current zone and occupies
        a connection.
        - arrive: the drone leaves a connection and enters a zone.
        - arrive_final: the drone enters the final zone and is marked as
        arrived.
        Args:
            drone: The drone executing the action.
            element: The zone or connection involved in the action.
            action: The type of action to execute.
        Raises:
            MapError: If a zone/connection's capacity is exceeded.
        """
        if action == ActionType.move:
            zone = element
            assert isinstance(zone, Zone)
            conn = None
            if drone.current_zone:
                drone.current_zone.remove_drone(drone)
                conn = self.find_connection(drone.current_zone, zone)
                if conn:
                    conn.add_drone(drone)
            if conn:
                conn.remove_drone(drone)
            zone.add_drone(drone)
        elif action == ActionType.enter_connection:
            connection = element
            assert isinstance(connection, Connection)
            if drone.current_zone:
                drone.current_zone.remove_drone(drone)
            drone.current_zone = None
            connection.add_drone(drone)
        elif action == ActionType.arrive:
            zone = element
            assert isinstance(zone, Zone)
            for conn in self.connections:
                if drone in conn.drones_on_link:
                    conn.remove_drone(drone)
                    break
            zone.add_drone(drone)
        elif action == ActionType.arrive_final:
            zone = element
            assert isinstance(zone, Zone)
            for conn in self.connections:
                if drone in conn.drones_on_link:
                    conn.remove_drone(drone)
            if drone.current_zone:
                drone.current_zone.remove_drone(drone)
            zone.add_drone(drone)
            drone.status = DroneStatus.arrived

    def simulate_turn(self) -> list[str]:
        """
        Simulate a single turn of the drone simulation using batch scheduling.
        This method performs the following steps:
        1. Activate idle drones and set their status to moving.
        2. Collect each drone's intended action for this turn, based on path.
        3. Sort drones by their ID to ensure consistent deterministic order.
        4. Perform capacity checks for zones and connections using a planned
        occupancy model:
        - plan_zone_in / plan_zone_out track zone occupancy changes
        - plan_conn_in / plan_conn_out / plan_conn_trans track connection
        occupancy
        5. For each drone, determine whether its intended move would violate
        any capacity constraints.
        - If it would, the drone status is set to 'waiting'.
        - If it would not, the drone is added to the `to_execute` list and
            planned occupancy is updated accordingly.
        6. Execute all allowed drone movements in `to_execute`:
        - Calls `execute_movement` to update drone and zone/connection states.
        - Collect movement output strings for logging/display.
        - Advance the drone's current_step and update its status (moving or
        arrived).
        Returns:
            list[str]: A list of movement strings for this turn, formatted for
                    logging or display. Each string represents a single drone's
                    executed action.
        Notes:
            - This implementation ensures that capacity constraints are never
            exceeded within a single turn.
            - Connections and zones are treated separately; movements may
            involve entering, transiting, or arriving at zones or connections.
            - Drones that cannot move due to capacity restrictions remain in
            the 'waiting' state and will be retried in subsequent turns.
            - The function relies on `execute_movement` and
            `get_movement_output`for updating drone states and generating log
            strings.
            - Temporary occupancy counters (`plan_zone_*`, `plan_conn_*`) allow
            multiple drones to be considered in a single turn without exceeding
            capacities.
        """
        self.current_turn += 1
        movements: list[str] = []
        intended: list[tuple[Drone, Zone | Connection, ActionType]] = []
        for drone in self.drones:
            if drone.status == DroneStatus.idle:
                drone.status = DroneStatus.moving
            if drone.status in (DroneStatus.moving, DroneStatus.waiting):
                if drone.current_step in drone.path:
                    element, action = drone.path[drone.current_step]
                    intended.append((drone, element, action))
        # Sort intended by drone ID
        intended.sort(key=lambda t: int(t[0].id[1:]))
        # Planned
        plan_zone_in: dict[str, int] = {}
        plan_zone_out: dict[str, int] = {}
        plan_conn_in: dict[str, int] = {}
        plan_conn_out: dict[str, int] = {}
        plan_conn_trans: dict[str, int] = {}
        to_execute: list[tuple[Drone, Zone | Connection, ActionType]] = []
        for drone, el, act in intended:
            zone_out_inc: int = 1 if drone.current_zone is not None else 0
            zone_in_inc: int = 0
            target_zone: Optional[Zone] = None
            conn_in_inc: int = 0
            target_conn: Optional[Connection] = None
            conn_out_inc: int = 0
            source_conn: Optional[Connection] = None
            conn_trans_inc: int = 0
            trans_conn: Optional[Connection] = None
            if (act == ActionType.arrive_final and isinstance(el, Zone)
                    and el.zone_type == ZoneType.restricted):
                for c in self.connections:
                    if drone in c.drones_on_link:
                        source_conn = c
                        conn_out_inc = 1
                        break
            if act in (ActionType.move, ActionType.arrive_final):
                assert isinstance(el, Zone)
                target_zone = el
                zone_in_inc = 1
                if drone.current_zone:
                    assert isinstance(el, Zone)
                    trans_conn = self.find_connection(drone.current_zone, el)
                if trans_conn:
                    conn_trans_inc = 1
            elif act == ActionType.enter_connection:
                assert isinstance(el, Connection)
                target_conn = el
                conn_in_inc = 1
            elif act == ActionType.arrive:
                assert isinstance(el, Zone)
                target_zone = el
                zone_in_inc = 1
                for c in self.connections:
                    if drone in c.drones_on_link:
                        source_conn = c
                        conn_out_inc = 1
                        break
            violate = False
            # Check source zone
            if drone.current_zone:
                z_name = drone.current_zone.name
                z = drone.current_zone
                cur = len(z.drones_present)
                p_in = plan_zone_in.get(z_name, 0)
                p_out = plan_zone_out.get(z_name, 0)
                if cur - (p_out + zone_out_inc) + p_in > z.max_drones:
                    violate = True
            # Check target zone
            if target_zone:
                z_name = target_zone.name
                z = target_zone
                cur = len(z.drones_present)
                p_in = plan_zone_in.get(z_name, 0)
                p_out = plan_zone_out.get(z_name, 0)
                if cur - p_out + (p_in + zone_in_inc) > z.max_drones:
                    violate = True
            # Check trans conn, p_out/p_in no effect here
            if trans_conn:
                c_id = str(id(trans_conn))
                cur = len(trans_conn.drones_on_link)
                p_in = plan_conn_in.get(c_id, 0)
                p_out = plan_conn_out.get(c_id, 0)
                p_trans = plan_conn_trans.get(c_id, 0)
                if (cur - p_out + p_in + (p_trans + conn_trans_inc)
                        > trans_conn.max_links):
                    violate = True
            # Check target conn, p_trans no effect here
            if target_conn:
                c_id = str(id(target_conn))
                cur = len(target_conn.drones_on_link)
                p_in = plan_conn_in.get(c_id, 0)
                p_out = plan_conn_out.get(c_id, 0)
                p_trans = plan_conn_trans.get(c_id, 0)
                if (cur - p_out + (p_in + conn_in_inc) + p_trans
                        > target_conn.max_links):
                    violate = True
            # Check source conn, p_trans no effect here
            if source_conn:
                c_id = str(id(source_conn))
                cur = len(source_conn.drones_on_link)
                p_in = plan_conn_in.get(c_id, 0)
                p_out = plan_conn_out.get(c_id, 0)
                p_trans = plan_conn_trans.get(c_id, 0)
                if (cur - (p_out + conn_out_inc) + p_in + p_trans
                        > source_conn.max_links):
                    violate = True
            if not violate:
                # Allow
                if drone.current_zone:
                    z_name = drone.current_zone.name
                    plan_zone_out[z_name] = plan_zone_out.get(z_name, 0) + 1
                if target_zone:
                    z_name = target_zone.name
                    plan_zone_in[z_name] = plan_zone_in.get(z_name, 0) + 1
                if trans_conn:
                    c_id = str(id(trans_conn))
                    plan_conn_trans[c_id] = plan_conn_trans.get(c_id, 0) + 1
                if target_conn:
                    c_id = str(id(target_conn))
                    plan_conn_in[c_id] = plan_conn_in.get(c_id, 0) + 1
                if source_conn:
                    c_id = str(id(source_conn))
                    plan_conn_out[c_id] = plan_conn_out.get(c_id, 0) + 1
                to_execute.append((drone, el, act))
            else:
                drone.status = DroneStatus.waiting
        # Execute
        for drone, el, act in to_execute:
            self.execute_movement(drone, el, act)
            output = self.get_movement_output(drone, el, act)
            if output:
                movements.append(output)
            drone.current_step += 1
            if act == ActionType.arrive_final:
                drone.status = DroneStatus.arrived
            else:
                drone.status = DroneStatus.moving
        return movements

    def simulate_all(self, max_turns: int = 100) -> list[str]:
        """
        Run the full simulation until all drones reach the goal.
        The simulation proceeds turn by turn until every drone has
        arrived or the maximum number of turns is exceeded. Summary
        statistics are printed upon completion.
        Args:
            max_turns: Maximum allowed number of simulation turns.
        Raises:
            MapError: If the simulation exceeds the maximum number of turns.
        Returns:
            A list of movement strings, one entry per simulation turn.
        """
        turns = 0
        all_movements = []
        total_moves = 0
        total_path_cost = 0
        for drone in self.drones:
            for _, (element, action) in drone.path.items():
                if isinstance(element, Zone):
                    total_path_cost += self.zone_cost(element)
        while any(drone.status != DroneStatus.arrived
                  for drone in self.drones):
            movements = self.simulate_turn()
            if movements:
                all_movements.append(" ".join(movements))
                total_moves += len(movements)
            turns += 1
            if turns > max_turns:
                raise MapError("Simulation exceeds max allowed turns")
        avg_moves_per_turn = total_moves / turns if turns > 0 else 0
        avg_turns_per_drone = turns / len(self.drones) if self.drones else 0

        print(f"\nTotal turns: {turns}")
        print(f"Total moves: {total_moves}")
        print(f"Avg moves/turn: {avg_moves_per_turn:.2f}")
        print(f"Avg turns/drone: {avg_turns_per_drone:.2f}")
        print(f"Total path cost: {total_path_cost}\n")
        return all_movements
