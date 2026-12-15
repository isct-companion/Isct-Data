"""The room table (`rooms/v1/rooms.json`, docs/rooms.md): how a room string is looked up, and what the file must
satisfy beyond its schema. The App applies the same lookup."""
import re
import unicodedata

HYPHENS = re.compile("[‐-―−]")  # the dashes NFKC leaves; `ー` is a letter
SEPARATORS = re.compile("[,、;/・]")  # after NFKC, so the full-width comma and slash are covered


def key(text):
    """The form a string is looked up by, and the one every alias in the file is written in."""
    return re.sub(r"\s", "", HYPHENS.sub("-", unicodedata.normalize("NFKC", text))).upper()


class Lookup:
    """What the table says a string means."""

    def __init__(self, table):
        self.rooms, self.buildings = {}, {}
        for index, items in ((self.rooms, table["rooms"]), (self.buildings, table["buildings"])):
            for item in items:
                for alias in item["aliases"]:
                    index.setdefault(alias, []).append(item["id"])
        self.lists = {item["alias"]: item["rooms"] for item in table["lists"]}
        self.not_rooms = set(table["notRooms"])

    def whole(self, text):
        """(kind, ids) for a string read as one: room, ambiguous (the candidates), list (all of them), building,
        not-room, or unknown."""
        name = key(text)
        if name in self.rooms:
            return ("room" if len(self.rooms[name]) == 1 else "ambiguous"), self.rooms[name]
        if name in self.lists:
            return "list", self.lists[name]
        if name in self.buildings:
            return "building", self.buildings[name]
        return ("not-room" if name in self.not_rooms else "unknown"), []

    def unread(self, text):
        """The parts of a string a maintainer has yet to settle, each with why (unknown or ambiguous). A string known
        as a whole has none; otherwise it is read part by part."""
        kind, _ = self.whole(text)
        if kind != "unknown":
            return [(text, kind)] if kind == "ambiguous" else []
        parts = [part for part in SEPARATORS.split(key(text)) if part]
        if len(parts) < 2:
            return [(text, kind)]
        return [(part, kind) for part in parts if (kind := self.whole(part)[0]) in ("unknown", "ambiguous")]


def check(table):
    """What the schema cannot say: (location in the file, message) of each fault."""
    faults = []
    buildings = {building["id"]: building for building in table["buildings"]}
    rooms = {room["id"] for room in table["rooms"]}
    seen, codes, owners = set(), set(), {}

    def alias(text, kind, location):
        if text != key(text):
            faults.append((location, f"Alias {text} is not in lookup form ({key(text)})"))
        owner = owners.setdefault(text, kind)
        if owner != kind:
            faults.append((location, f"Alias {text} is also a {owner} alias"))

    for group, kind in (("buildings", "building"), ("rooms", "room")):
        for i, item in enumerate(table[group]):
            if item["id"] in seen:
                faults.append(((group, i, "id"), "Id is listed twice"))
            seen.add(item["id"])
            for j, text in enumerate(item["aliases"]):
                alias(text, kind, (group, i, "aliases", j))
    for i, building in enumerate(table["buildings"]):
        if building["campus"] not in table["campuses"]:
            faults.append((("buildings", i, "campus"), "Campus is not listed"))
    for i, room in enumerate(table["rooms"]):
        building = buildings.get(room["buildingId"])
        if not building:
            faults.append((("rooms", i, "buildingId"), "Building is not listed"))
        elif "code" in room:
            if (building["campus"], room["code"]) in codes:
                faults.append((("rooms", i, "code"), "Another room of this campus has the code"))
            codes.add((building["campus"], room["code"]))
            if key(room["code"]) not in room["aliases"]:
                faults.append((("rooms", i, "aliases"), "The code itself must be an alias"))
    listed = set()
    for i, item in enumerate(table["lists"]):
        alias(item["alias"], "list", ("lists", i, "alias"))
        if item["alias"] in listed:
            faults.append((("lists", i, "alias"), "The list is given twice"))
        listed.add(item["alias"])
        faults += [(("lists", i, "rooms", j), "Room is not listed") for j, room in enumerate(item["rooms"]) if room not in rooms]
    for i, text in enumerate(table["notRooms"]):
        alias(text, "not-room", ("notRooms", i))
    return faults
