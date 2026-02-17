import os
from typing import Optional
from models import Map, Zone, ZoneType, Connection, ActionType, DroneStatus


class Color:
    """
    ANSI color helper for terminal text styling.
    This class provides predefined ANSI escape codes for common colors
    and supports a rainbow sequence for animated color effects.
    Attributes:
        reset: ANSI code to reset color/style.
        red, green, yellow, blue, purple, cyan, orange, white, black, brown,
        maroon, gold, darked, violet, crimson, gray: ANSI color codes.
        _rainbow_seq: List of colors used for rainbow animation.
        _rainbow_frame: Counter to track current frame in rainbow sequence.
    """
    def __init__(self) -> None:
        self.reset: str = "\033[0m"
        self.red: str = "\033[31m"
        self.green: str = "\033[32m"
        self.yellow: str = "\033[33m"
        self.blue: str = "\033[34m"
        self.purple: str = "\033[35m"
        self.cyan: str = "\033[36m"
        self.orange: str = "\033[38;5;208m"
        self.white: str = "\033[97m"
        self.black: str = "\033[30m"
        self.brown: str = "\033[38;5;94m"
        self.maroon: str = "\033[38;5;88m"
        self.gold: str = "\033[38;5;220m"
        self.darked: str = "\033[38;5;124m"
        self.violet: str = "\033[38;5;177m"
        self.crimson: str = "\033[38;5;160m"
        self.gray: str = "\033[90m"
        self._rainbow_seq: list[str] = [self.red, self.orange, self.yellow,
                                        self.green, self.cyan, self.blue,
                                        self.purple]
        self._rainbow_frame: int = 0

    def rainbow(self) -> str:
        """
        Get the next color in the rainbow sequence.
        Returns:
            str: ANSI escape code for the current rainbow color.
        Behavior:
            - Cycles through a predefined rainbow sequence: red → orange →
            yellow → green → cyan → blue → purple.
            - Each call advances the frame, so repeated calls produce an
            animated rainbow effect.
        """
        color = self._rainbow_seq[self._rainbow_frame % len(self._rainbow_seq)]
        self._rainbow_frame += 1
        return color


class Visualizer:
    """
    Terminal-based visualization for drone movements on a Map.
    This class provides methods to display the map, zones, and drones
    in a styled terminal grid. Zones are color-coded by type or by
    custom color metadata. Drones are shown at their current zones,
    and in-transit movements across connections are displayed separately.
    Features:
        - Terminal color support (ANSI escape codes)
        - Rainbow coloring for zones with color="rainbow"
        - Dynamic updates each simulation turn
        - Shows statistics: number of arrived drones, total moves, etc.
        - Optional start and goal highlighting
        - Supports interactive, turn-by-turn simulation
    """
    def __init__(self, map_obj: Map, start_zone: Optional[Zone] = None,
                 goal_zone: Optional[Zone] = None) -> None:
        """
        Initialize the Visualizer.
        Args:
            map_obj: The Map object to visualize, including zones and drones.
            start_zone: Optional Zone representing the start hub (highlighted
            green).
            goal_zone: Optional Zone representing the goal hub (highlighted
            green).
        Attributes:
            colors: Instance of the Color helper class for ANSI codes.
            current_turn: Tracks the current simulation turn.
            min_x, max_x, min_y, max_y: Coordinate bounds of the map.
            pos_to_zone: Cached mapping from (x, y) coordinates to Zone
            objects.
            cell_width: Number of characters per cell when drawing the map.
            zone_symbol: Character used for zone backgrounds.
        """
        self.map = map_obj
        self.start_zone = start_zone
        self.goal_zone = goal_zone
        self.colors = Color()
        self.current_turn = 0

        if not self.map.zones:
            self.min_x = self.max_x = self.min_y = self.max_y = 0
        else:
            xs = [z.x for z in self.map.zones]
            ys = [z.y for z in self.map.zones]
            self.min_x, self.max_x = min(xs), max(xs)
            self.min_y, self.max_y = min(ys), max(ys)

        self.pos_to_zone: dict[tuple[int, int], Zone] = {
            (z.x, z.y): z for z in self.map.zones}

        # Display settings
        self.cell_width = 9          # characters per cell
        self.zone_symbol = "█"       # zone background

    def get_zone_style(self, zone: Zone) -> tuple[str, str]:
        """
        Determine the ANSI color style for a given zone.
        Zones can be styled by:
            - Custom color specified in zone.color
            - Zone type (normal, blocked, restricted, priority)
            - Start or goal highlighting
            - Rainbow sequence animation if color="rainbow"
        Args:
            zone: The Zone object to style.
        Returns:
            A tuple (foreground_color, reset_color):
                - foreground_color: ANSI code for text color
                - reset_color: ANSI code to reset terminal styling
        """
        c = self.colors

        if zone.color and zone.color.lower() == "rainbow":
            col = self.colors.rainbow()
            return col, c.reset

        if zone.color:
            color_name = zone.color.lower()
            if hasattr(c, color_name):
                return getattr(c, color_name), c.reset
            return c.blue, c.reset

        if zone == self.start_zone or zone == self.goal_zone:
            return c.green, c.reset

        if zone.zone_type == ZoneType.blocked:
            return c.gray, c.reset
        elif zone.zone_type == ZoneType.restricted:
            return c.purple, c.reset
        elif zone.zone_type == ZoneType.priority:
            return c.cyan, c.reset
        elif zone.zone_type == ZoneType.normal:
            return c.blue, c.reset

    def clear_screen(self) -> None:
        """Clear the terminal screen on Linux."""
        os.system('clear')

    def draw_map(self) -> None:
        """
        Render the current map state in the terminal.
        Displays:
            - Grid of zones with color-coded backgrounds
            - Zone names or drone IDs if drones are present
            - Drones in transit across connections
            - Turn number and statistics: total drones and arrived drones
        Notes:
            - Zones occupy a fixed-width cell (self.cell_width)
            - Multiple drones in a zone are summarized (up to 2 IDs or count)
            - Start and goal hubs are highlighted green
            - Restricted, priority, and blocked zones use distinct colors
        """
        self.clear_screen()
        print(f"Turn {self.current_turn}")
        print(f"Drones: {len(self.map.drones)}")
        arrived_drones = sum(1 for d in self.map.drones
                             if d.status == DroneStatus.arrived)
        print(f"Arrived: {arrived_drones}\n")

        for y in range(self.max_y, self.min_y - 1, -1):
            line = []
            for x in range(self.min_x, self.max_x + 1):
                pos = (x, y)
                zone = self.pos_to_zone.get(pos)
                if zone:
                    fg, reset = self.get_zone_style(zone)

                    # Show drones in zone
                    d_here = [d for d in zone.drones_present
                              if d.status not in (DroneStatus.arrived,
                                                  DroneStatus.idle)]
                    if d_here:
                        if len(d_here) == 1:
                            symbol = f"{d_here[0].id}"
                        elif len(d_here) <= 2:
                            symbol = "".join(f"{d.id}" for d in d_here[:2])
                        else:
                            symbol = f"{len(d_here)}D"
                        symbol = symbol[:self.cell_width-1].ljust(
                            self.cell_width-1) + "█"
                    else:
                        name_part = zone.name[:self.cell_width-1].ljust(
                            self.cell_width-1)
                        symbol = f"{name_part}█"

                    line.append(fg + symbol + reset)
                else:
                    line.append(" " * self.cell_width)

            print("".join(line))
        print("\n")

        transit: list[str] = []
        for drone in self.map.drones:
            if drone.status == DroneStatus.moving:
                step_index = drone.current_step - 1
                if step_index >= 0 and step_index in drone.path:
                    element, action = drone.path[step_index]
                    if action == ActionType.enter_connection:
                        conn = element
                        assert isinstance(conn, Connection)
                        from_c = self.get_zone_style(conn.from_zone)[0]
                        to_c = self.get_zone_style(conn.to_zone)[0]
                        transit.append(
                            f"{from_c}{conn.from_zone.name}{self.colors.reset}"
                            f" → {to_c}{conn.to_zone.name}{self.colors.reset} "
                            f": {drone.id}")

        if transit:
            print("In transit:")
            for t in transit:
                print(t)
            print()

    def run_with_visualization(self, max_turns: int = 100) -> list[str]:
        """
        Simulate drone movements with interactive terminal visualization.
        Displays the map each turn, showing drone positions and movements
        until all drones reach the goal, or max_turns is exceeded.
        Args:
            max_turns: Maximum number of turns allowed to prevent infinite
            loops.
        Returns:
            A list of strings, where each string represents the movements
            that occurred in a given turn.
        Interactive Features:
            - Waits for user input to proceed to the next turn
            - Allows quitting early by entering 'q', 'quit', or 'exit'
            - Prints statistics at the end: total turns, total moves,
              average moves per turn, average turns per drone, total path cost
        Raises:
            Exception: If simulation exceeds max_turns.
        """
        turns = 0
        all_movements = []
        total_moves = 0
        total_path_cost = 0
        for drone in self.map.drones:
            for _, (element, _) in drone.path.items():
                if isinstance(element, Zone):
                    total_path_cost += self.map.zone_cost(element)

        self.current_turn = 0
        self.draw_map()
        print("Press Enter to start simulation...")
        input()

        while any(drone.status != DroneStatus.arrived
                  for drone in self.map.drones):

            movements = self.map.simulate_turn()
            self.current_turn = self.map.current_turn
            self.draw_map()

            if movements:
                print("Movements:", " ".join(movements))
                all_movements.append(" ".join(movements))
                total_moves += len(movements)
            else:
                print("(no movement)")
                all_movements.append("")

            turns += 1
            if turns > max_turns:
                raise Exception("Simulation exceeds max allowed turns")

            print("\nPress Enter for next turn... (q + Enter to quit)")
            cmd = input().strip().lower()
            if cmd in ("q", "quit", "exit"):
                break

        avg_moves_per_turn = total_moves / turns if turns > 0 else 0
        avg_turns_per_drone = turns / len(
            self.map.drones) if self.map.drones else 0

        print(f"\nTotal turns: {turns}")
        print(f"Total moves: {total_moves}")
        print(f"Avg moves/turn: {avg_moves_per_turn:.2f}")
        print(f"Avg turns/drone: {avg_turns_per_drone:.2f}")
        print(f"Total path cost: {total_path_cost}\n")

        return all_movements
