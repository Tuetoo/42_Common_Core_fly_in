"""
Parser module for loading and validating map files.
This module reads a text-based map description, validates its syntax,
and constructs a Map object populated with zones, connections, and drones.
"""
from models import (Map, Zone, Connection, Drone, ZoneType, MapError,
                    InvalidZoneError, InvalidConnectionError)
from typing import Optional
import re


class Parser:
    """Parse a map file and construct a Map instance."""
    def __init__(self, file: str):
        """
        Initialize a Parser.
        Args:
            file: Path to the map file to be parsed.
        """
        self.file = file
        self.lines: list[str] = []
        self.map: Map = Map()
        self.zone_seen: set[str] = set()
        self.connection_seen: set[frozenset[str]] = set()
        self.start_seen = False
        self.end_seen = False
        self.start_zone: Optional[Zone] = None
        self.goal_zone: Optional[Zone] = None

    def read_file(self) -> list[str]:
        """
        Read the map file and return cleaned, non-empty lines.
        Comments (lines starting with '#') and empty lines are ignored.
        Raises:
            FileNotFoundError: If the file cannot be found.
        Returns:
            A list of cleaned lines from the file.
        """
        self.lines = []
        try:
            with open(self.file, "r") as f:
                for i, line in enumerate(f, start=1):
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    self.lines.append(line)
        except FileNotFoundError:
            raise FileNotFoundError(f"File '{self.file}' not found")
        return self.lines

    def parse_nb_drones(self, line: str, line_num: int) -> int:
        """
        Parse the number of drones definition.
        Args:
            line: Line containing the nb_drones definition.
            line_num: Line number in the file (for error reporting).
        Raises:
            MapError: If the format or value is invalid.
        Returns:
            The number of drones.
        """
        try:
            key, value = line.split(":", 1)
        except ValueError:
            raise MapError(f"Line{line_num}: Expected format nb_drones: <int>")
        if key.strip() != "nb_drones":
            raise MapError(f"Line{line_num}: Expected nb_drones, got '{key}'")
        try:
            nb = int(value.strip())
        except ValueError:
            raise MapError(f"Line{line_num}: nb_drones must be an integer")
        if nb <= 0:
            raise MapError(f"Line{line_num}: nb_drones must be positive"
                           " integers")
        return nb

    def parse_zone(self, line: str, line_num: int) -> Zone:
        """
        Parse a zone definition line.
        Args:
            line: Line describing the zone.
            line_num: Line number in the file.
        Raises:
            InvalidZoneError: If the zone definition is invalid.
        Returns:
            A Zone instance.
        """
        color: Optional[str] = None
        max_drones: int = 1
        zone_type: ZoneType = ZoneType.normal
        try:
            key, rest = line.split(":", 1)
        except ValueError:
            raise InvalidZoneError(f"Line {line_num}: Invalid zone format")
        rest = rest.strip()
        # zone.name space x space y (space) (attributes)
        m = re.match(r"([^\s-]+)\s+(-?\d+)\s+(-?\d+)\s*(\[.*\])?", rest)
        if not m:
            raise InvalidZoneError(f"Line{line_num}: Cannot parse zone line:"
                                   f" '{line}'")

        name, x_str, y_str, attrs = m.groups()
        try:
            x = int(x_str)
            y = int(y_str)
        except ValueError:
            raise InvalidZoneError(f"Line{line_num}: Invalid coordinates for "
                                   f"zone '{name}', must be integers")

        if name in self.zone_seen:
            raise InvalidZoneError(f"Line{line_num}: Duplicated zone name:"
                                   f" '{name}'")
        self.zone_seen.add(name)

        if attrs:
            attrs = attrs.strip("[]").split()
            for attr in attrs:
                if "=" not in attr:
                    raise InvalidZoneError(f"Line{line_num}: Invalid metadata "
                                           f"'{attr}' in line '{line}'")
                k, v = attr.split("=", 1)
                k = k.strip()
                v = v.strip()
                if k == "color":
                    color = v
                elif k == "max_drones":
                    try:
                        max_drones = int(v)
                        if max_drones <= 0:
                            raise ValueError()
                    except ValueError:
                        raise InvalidZoneError(f"Line{line_num}: max_drones "
                                               "must be a positve integer")
                elif k == "zone":
                    try:
                        zone_type = ZoneType(v)
                    except ValueError:
                        raise InvalidZoneError(f"Line{line_num}: Unknown zone "
                                               f"type '{v}' in line '{line}'")

        zone = Zone(name=name, x=x, y=y, color=color,
                    max_drones=max_drones, zone_type=zone_type)
        if key == "start_hub":
            if self.start_seen:
                raise InvalidZoneError(f"Line{line_num}: only one start_hub is"
                                       " allowed")
            self.start_seen = True
            self.start_zone = zone
        if key == "end_hub":
            if self.end_seen:
                raise InvalidZoneError(f"Line{line_num}: only one end_hub is"
                                       " allowed")
            self.end_seen = True
            self.goal_zone = zone

        return zone

    def parse_connection(self, line: str, map_obj: Map,
                         line_num: int) -> Connection:
        """
        Parse a connection definition line.
        Args:
            line: Line describing the connection.
            map_obj: Map containing already parsed zones.
            line_num: Line number in the file.
        Raises:
            InvalidConnectionError: If the connection is invalid.
        Returns:
            A Connection instance.
        """
        max_links: int = 1
        try:
            key, rest = line.split(":", 1)
        except ValueError:
            raise InvalidConnectionError(f"Line{line_num}: Invalid connection"
                                         "format")
        rest = rest.strip()
        # zone.name - zone.name (space) (attribute)
        m = re.match(r"([^\s-]+)-([^\s-]+)\s*(\[.*\])?", rest)
        if not m:
            raise InvalidConnectionError(f"Line{line_num}: Cannot parse "
                                         f"connection line: '{line}'")

        from_name, to_name, attrs = m.groups()
        from_zone = map_obj.find_zone(from_name)
        to_zone = map_obj.find_zone(to_name)
        if not from_zone or not to_zone:
            raise InvalidConnectionError(f"Line{line_num}: Zones '{from_name}'"
                                         f"or '{to_name}' not found")

        conn_key = frozenset([from_name, to_name])
        if conn_key in self.connection_seen:
            raise InvalidConnectionError(f"Line{line_num}: Duplicated "
                                         f"connection between '{from_name}' "
                                         f"and '{to_name}'")
        self.connection_seen.add(conn_key)

        if attrs:
            attrs = attrs.strip("[]").split()
            for attr in attrs:
                if "=" not in attr:
                    raise InvalidConnectionError(f"Line{line_num}: Invalid "
                                                 f"metadata '{attr}'")
                k, v = attr.split("=", 1)
                if k.strip() == "max_link_capacity":
                    try:
                        max_links = int(v.strip())
                        if max_links <= 0:
                            raise ValueError()
                    except ValueError:
                        raise InvalidConnectionError(f"Line{line_num}: "
                                                     "max_links must be a "
                                                     "positve integer")
        return Connection(from_zone=from_zone, to_zone=to_zone,
                          max_links=max_links)

    def parse_map(self) -> Map:
        """
        Parse the entire map file and build a Map object.
        Raises:
            MapError: If the map is invalid or inconsistent.
        Returns:
            A fully initialized Map instance.
        """
        lines = self.read_file()
        map_obj = Map()
        nb_drones: Optional[int] = None

        for i, line in enumerate(lines, start=1):
            if line.startswith("nb_drones:"):
                if nb_drones is not None:
                    raise MapError(f"Line{i}:nb_drones defined more than once")
                nb_drones = self.parse_nb_drones(line, i)
            elif any(line.startswith(prefix)
                     for prefix in ["hub:", "start_hub:", "end_hub:"]):
                zone = self.parse_zone(line, i)
                map_obj.zones.append(zone)

        if nb_drones is None:
            raise MapError("nb_drones is missing")

        if not self.start_seen or not self.end_seen:
            raise InvalidZoneError("Map must have exactly one start_hub and"
                                   " one end_hub")

        if self.start_zone is None or self.goal_zone is None:
            raise InvalidZoneError("Start or goal hub not found")
        self.start_zone.max_drones = nb_drones
        self.goal_zone.max_drones = nb_drones

        if (self.start_zone.zone_type == ZoneType.blocked or
                self.goal_zone.zone_type == ZoneType.blocked):
            raise MapError("Start or goal cannot be blocked")

        for i, line in enumerate(lines, start=1):
            if line.startswith("connection:"):
                connection = self.parse_connection(line, map_obj, i)
                map_obj.connections.append(connection)

        for i in range(nb_drones):
            id = f"D{i+1}"
            drone = Drone(id=id, current_zone=self.start_zone)
            map_obj.drones.append(drone)
            self.start_zone.add_drone(drone)

        if not map_obj.is_reachable(self.start_zone, self.goal_zone):
            raise MapError("Goal is not reachable from start")

        if not map_obj.check_connected(self.start_zone):
            raise MapError("The map is not fully connected")

        return map_obj
