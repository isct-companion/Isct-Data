# Campus map export

[README](../README.md) · [データ仕様と収録範囲](data.md)

The campus map is one gzip file per format version. Each file contains every supported campus,
including the buildings, indoor geometry and room search directory. Format 3 adds Tamachi CIC.
Schema: [campus-map-v3.schema.json](../schema/campus-map-v3.schema.json).
Validator: `scripts/validate_campus_map.py`, run by `scripts/validate_datasets.py` in CI.

## Where the data comes from

The file is built in a private repository of the `isct-companion` organisation, which holds the baseline floor
geometry, the official source files it was refined from (accessibility maps, room tables, evacuation plans),
the maintained correction layer and the tools. That material stays private because the baseline geometry's
provenance and licence are not confirmed. The owner allowed publication of this export on 2026-11-10; only the
finished export is public.

A change arrives through the maintainers' data service, which is the only writer of this repository: it reads
that repository's `main`, runs its own export step, checks the file as below and compares it by id with the
published one. The same export makes the [room table](rooms.md), and a change to both is one commit. A maintainer reviews the comparison and publishes it; the commit names the source commit it came
from, replaces the file and refreshes its index entry. No schedule writes it.

## Index entry

`index.json` has one top-level key beside `academicYears` and `admissionYears`:

```json
"campusMap": {
  "1": { "source": "campus-map/v1/campus-map.json.gz", "hash": "<sha256 hex of the .gz bytes>", "ts": "<UTC RFC 3339>" },
  "2": { "source": "campus-map/v2/campus-map.json.gz", "hash": "<sha256 hex of the .gz bytes>", "ts": "<UTC RFC 3339>" },
  "3": { "source": "campus-map/v3/campus-map.json.gz", "hash": "<sha256 hex of the .gz bytes>", "ts": "<UTC RFC 3339>" }
}
```

The key is the format version as a string. The entry has exactly `source`, `hash` and `ts`, like every other
indexed source. Unlike the JSON datasets, whose hash is taken over canonical JSON, `hash` is the SHA-256 of
the gzip file's bytes. `scripts/update_subscription_index.py` writes the hash and timestamp.

## Versioning

A later format gets a new key and a new directory; an older one stays, frozen, for the app releases that read it,
and is never updated again. The app reads only its own version key and never reads another format.

| Version | Directory | Since | Change |
| --- | --- | --- | --- |
| 1 | `campus-map/v1/` | 2026-11-13 | First format. Frozen since 2026-11-15. |
| 2 | `campus-map/v2/` | 2026-11-15 | `buildings[].streetLevelId` added: the floor the building is entered from. |
| 3 | `campus-map/v3/` | 2026-12-01 | Campus directory and a known floor for rooms without geometry. |

On 2026-11-15 two formats were published and withdrawn before any app release read them, the one exception to the
rule above. The first version 2 marked the main entrance on the entrance (`entrances[].principal`); a version 3
named it from the building (`principalEntranceId`, which could be another building's entrance). The owner chose the
building's street level instead: version 2 was replaced in place and version 3 was removed.

## The file

gzip of one UTF-8 JSON object, with deterministic bytes: sorted features, gzip mtime 0, no timestamps inside.
Keys are camelCase. Coordinates are WGS84 `[lng, lat]` with at most 7 decimals. Ids are stable: an id never
changes meaning, and a feature that is gone takes its id with it. The compressed size is about 0.5 MB; the
decompressed JSON stays under 16 MB (16,000,000 bytes).

```json
{
  "formatVersion": 3,
  "campuses": {"ookayama": {"name": {"ja": "大岡山", "en": "Ookayama"}, "bounds": [139.674, 35.596, 139.690, 35.613]}},
  "attribution": ["© OpenStreetMap contributors (ODbL)"],
  "buildings": [
    {
      "id": "uuid",
      "campus": "ookayama",
      "name": { "ja": "西9号館", "en": "West Bldg. 9" },
      "codes": ["W9"],
      "center": [139.68, 35.60],
      "footprint": [[[[139.68, 35.60], "..."]]],
      "streetLevelId": "uuid",
      "levels": [
        { "id": "uuid", "ordinal": 0, "name": "1F", "outline": [[[[139.68, 35.60], "..."]]] }
      ],
      "entrances": [
        { "id": "uuid", "point": [139.68, 35.60], "name": { "ja": "玄関1" }, "levelId": "uuid" }
      ]
    }
  ],
  "units": [
    { "id": "uuid", "levelId": "uuid", "category": "classroom", "roomId": "uuid", "label": "W9-202",
      "center": [139.68, 35.60], "polygon": [[[139.68, 35.60], "..."]] }
  ],
  "amenities": [
    { "id": "uuid", "levelId": "uuid", "category": "elevator", "point": [139.68, 35.60] }
  ],
  "linework": [
    { "levelId": "uuid", "tone": "wall", "widthM": 0.15, "lines": [[[139.68, 35.60], "..."]] }
  ],
  "rooms": [
    { "id": "uuid", "code": "W9-202", "buildingId": "uuid", "levelId": null, "unitIds": ["uuid"] }
  ],
  "aliases": { "W9-202": ["uuid"], "M112": ["uuid", "uuid"] }
}
```

### Field rules

- `campuses`: stable campus keys with localized names and WGS84 bounds in west, south, east, north order. Consumers discover campuses from these keys. Adding a campus is a data update.
- `buildings`: every building with a footprint. `campus` references a key in the directory. `name.ja` always,
  `name.en` when known. `codes` are the distinct building prefixes of its rooms' codes (the part before the
  last `-`), sorted; may be empty. `center` is where the app draws the building's name, inside its footprint.
  `footprint` and `outline` are GeoJSON MultiPolygon coordinates. `levels` are
  sorted by `ordinal` ascending (B1 = -1, 1F = 0) and may be empty. `entrances` may be empty: a building whose
  doors are not known has none, and the app falls back to `center`. `entrances[].name` and `levelId` may be `null`.
  `streetLevelId` is the level the building is entered from, which the app opens first: one of its own `levels`,
  and `null` only when `levels` is empty. Where a source names that floor it is used (西4号館: メインエントランスは
  ３階です; 西2号館 and 西8号館(W) are entered on 3F through their neighbour's door); otherwise it is 1F, else the
  level nearest 1F, the upper one on a tie.
- `units`: `category` is one of `classroom room corridor elevator_lobby restroom stairs lounge porch`
  (`room` is a room with no known name; `porch` is outdoors). `polygon` is GeoJSON Polygon coordinates (one outer
  ring, then holes). A unit drawn as several parts becomes one unit per part, the later ids suffixed `#2`, `#3`.
  `roomId` links to `rooms[].id` or is `null`. `label` is the room code for a unit with a room, else the unit's
  own name, else `null`.
- `amenities`: `category` is one of `elevator stairs restroom restroom.male restroom.female restroom.wheelchair
  aed lounge lounge.women lounge.international rest_room calm_down study_room`. `restroom` means the gender is not
  confirmed; `restroom.male` and `restroom.female` are confirmed by an official page; `restroom.wheelchair` is a
  multipurpose restroom (多目的トイレ). A fact known only from text, with no position, is not in the file.
- `linework`: the floor's line drawing. `tone` is `wall` for black strokes, `detail` for the gray `#a8a8a8`
  ones. `widthM` is the stroke width in metres (`0` is a hairline). `lines` is MultiLineString coordinates.
- `rooms`: every current room whose building is in `buildings`. `unitIds` may be empty: the room is known to be
  in that building but has no drawn shape yet. For these rooms, a known mapped floor is given by `levelId`, otherwise null. For rooms with units, use the levels of those units and leave `levelId` null.
- `aliases`: the spellings as the app releases before the [room table](rooms.md) read them; later ones look rooms up
  in the table. Normalised spelling to room ids, sorted by key. A spelling that fits several rooms lists them all
  (`M112` is M-112 and the old name of MI1-105); the app must not pick one. Every room's own `code` is a key.
  Old room names stay aliases.
- **Alias normalisation**, applied to the keys here and by the app to a room string before lookup: Unicode NFKC,
  then remove every whitespace character, then uppercase.
- Nothing else: no provenance, capacity, equipment or coverage notes, and no `x_` fields.

## Validation

`scripts/validate_campus_map.py` checks, for every `campusMap` entry: the file exists at
`campus-map/v<version>/campus-map.json.gz` and nothing else is in `campus-map/`; `hash` matches the file's bytes;
the decompressed size is under 16,000,000 bytes; the schema, `formatVersion` equal to the key; every `levelId`,
`buildingId`, `roomId`, `unitIds` entry and alias target resolves; a unit's room lists the unit and the other way
round; ids are unique; every coordinate lies in its campus's box and has at most 7 decimals; every ring is closed;
levels are sorted by ordinal, `codes` match the rooms, alias keys are normalised and every room code is an alias;
from format 2, every building's `center` lies inside its `footprint`;
from format 2, a building with levels has a `streetLevelId` that is one of them, and one with none has `null`.

## Attribution

Building outlines that come from OpenStreetMap are © OpenStreetMap contributors, available under the Open
Database License (ODbL). The `attribution` array lists what the app must show with the map.
