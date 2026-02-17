"""
Main entry point for drone path simulation.
This script reads a map file describing zones, connections, and drones,
plans the shortest paths for all drones from the start hub to the end hub,
and simulates their movements. Optionally, it can visualize the simulation
turn by turn in the terminal with colored zones and drone positions.
Usage:
    python3 main.py <map_file> [--viz]

Arguments:
    <map_file> : Path to the map file to be loaded.
    --viz      : Optional flag to enable terminal visualization.
Behavior:
    1. Parses the map file using the Parser class, validating zones and
    connections.
    2. Initializes the Map object and drones.
    3. Assigns the shortest paths from start to goal for all drones.
    4. Simulates all drone movements either:
       - With visualization (--viz flag), showing each turn and drone
       positions.
       - Without visualization, printing movements per turn.
    5. Prints the movements for each turn and final statistics.
Exits:
    - 1 : If the map file is missing, invalid, or parsing fails.
    - 1 : If simulation errors occur.
"""

from parser import Parser
from visualizer import Visualizer
import sys


def main() -> None:
    """
    Main function to load map, assign paths, and simulate drone movements.
    Steps:
        1. Parse command-line arguments for map file and visualization flag.
        2. Load and parse the map file using Parser.
        3. Assign paths to all drones using the Map's assign_paths method.
        4. Run the simulation:
           - With visualization if '--viz' flag is provided.
           - Otherwise, simulate without visualization.
        5. Print turn-by-turn movements to the console.
    Exceptions:
        - Catches errors during map parsing or simulation and prints
          a descriptive error message before exiting.
    Returns:
        None
    """
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Usage: python3 main.py <map_file> [--viz]")
        sys.exit(1)

    map_file = sys.argv[1]
    use_visualization = "--viz" in sys.argv

    try:
        parser = Parser(map_file)
        map_obj = parser.parse_map()
        start_zone = parser.start_zone
        goal_zone = parser.goal_zone
        if start_zone is None or goal_zone is None:
            print("Error: Map must have start and goal zone")
            sys.exit(1)
        map_obj.assign_paths(start_zone, goal_zone)

    except Exception as e:
        print(f"Error parsing map: {e}")
        sys.exit(1)

    try:
        if use_visualization:
            visualizer = Visualizer(map_obj, start_zone=parser.start_zone,
                                    goal_zone=parser.goal_zone)
            all_movements = visualizer.run_with_visualization(max_turns=100)
        else:
            all_movements = map_obj.simulate_all(max_turns=100)
        if all_movements:
            for turn_num, movements in enumerate(all_movements, start=1):
                print(f"Turn {turn_num}: {movements}")
        else:
            print("No movements")
    except Exception as e:
        print(f"Error during simulation: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
