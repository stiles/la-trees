# LA trees plan

## Goal

Keep public tree data for Los Angeles County as current as each source allows, in one consistent format, with as little manual work as possible.

Attention goes first to the City of Los Angeles, then unincorporated LA County and the largest cities. Every other city gets a records request on a fixed cycle. Some data will be years old. That's acceptable if the age is recorded and visible.

## Where things stand

Counts and endpoints checked Dec. 31, 2026.

### Coverage

- 48 of the county's 88 cities have a spatial file in the repo. Unincorporated LA County does too.
- 40 cities have no usable spatial data. 32 were asked before and eight never were: Avalon, Bradbury, Hidden Hills, Industry, Irwindale, La Habra Heights, Rolling Hills and Vernon.
- The largest gaps are Torrance, West Covina, Compton, Hawthorne, Lakewood and Baldwin Park.
- Most files were added in one commit on March 23, 2024, and are older than that. Nine have dates inside them, which run from 2016 to 2019. The age of most others is unknown.

### Live sources

| Source | Live records | In repo | Last edited | Notes |
| --- | ---: | ---: | --- | --- |
| City of Los Angeles | 925,735 | 540,668 | Not published | Only `site_id` and `tree_common`. About 663,000 are trees. The rest are vacant sites, stumps, 7,898 obsolete sites and 10,627 sites added through MyLA311 with no species |
| LA County Public Works | 196,634 | 96,053 | Dec. 31, 2026 | 166,843 active and 29,791 vacant. Has species, diameter and height |
| Pasadena | 57,070 | 57,070 | March 14, 2023 | Works, but the city isn't updating it |
| Santa Monica | 34,992 | 35,235 | Not published | Works |
| Beverly Hills | 27,468 | 26,955 | Not published | Species only. Item page modified June 2024 |
| Marina del Rey | 1,730 | None | Dec. 24, 2026 | Run by County Beaches and Harbors |
| Long Beach | No inventory found | 140,822 | | The portal dataset has 1,728 grant-funded trees. The full inventory needs a request |

The "In repo" column counts the files in `data/municipalities/`. Current versions of the City of LA and LA County data are built in `data/current/`, which isn't committed.

The City of LA's public layer might not be updated. All 925,735 records were identical on May 3 and Dec. 31, 2026: none added, removed or changed. The city's own system is probably newer, so the city gets a records request too. The letter asks for diameter, height, condition and dates, which the public layer lacks.

### Problems still to fix

Data:

- The repo's City of LA file has 540,668 rows but only 278,423 distinct points. Replace it with the TreeKeeper data.
- Burbank's full inventory, 37,178 records, was only in the combined file on S3. It's now in `burbank-all.geojson`, but about 12% of its points fall outside the city.
- About 6,100 of the 31,331 points in the Cerritos file are in Norwalk or other cities. The map leaves them out.
- The countywide file of all trees on S3 dates to May 2024. It lacks the current City of LA and LA County data and several cities that are now on the map.
- Files mix coordinate systems. Eight or more use State Plane feet (EPSG:2229) in GeoJSON.

## How places are grouped

| Group | Places | Method | Target age |
| --- | --- | --- | --- |
| 1. Core | City of Los Angeles, unincorporated LA County | Automated weekly | Under 2 weeks |
| 2. Live | Santa Monica, Beverly Hills, Marina del Rey, Pasadena | Automated monthly | Under 2 months since the last check |
| 3. Large cities | Long Beach, Santa Clarita, Glendale, Lancaster, Palmdale, Pomona, Torrance, El Monte, Downey, Inglewood, West Covina, Norwalk, Burbank | Records request every year | Under 18 months |
| 4. Everyone else | The other 71 cities | Records request every three years | Under 4 years |

Pasadena also gets the yearly request while its public layer is out of date. A city moves to group 2 when it has a public layer that covers its full inventory.

Weekly is enough for the City of LA. The layer has no edit date, so each check needs a full download, which takes about three minutes. The City of LA also gets the yearly request until its public layer starts changing.

## Records to keep

Two CSV files in git track places and requests. They can be edited by hand, reviewed in a diff and read by GitHub Actions.

`registry/places.csv` has one row for each of the 88 cities, plus unincorporated LA County and Marina del Rey:

- `slug`, `name`, `population`, `group`
- `method` (`wfs`, `esri`, `request`) and `source_url`
- `request_via` and `request_contact`: where to send a records request
- `source_date`: when the inventory was current, according to the source. Blank if unknown
- `collected_date`: when we got it
- `checked_date`: when we last looked
- `site_count`, `tree_count`, `next_due`, `notes`

`source_date` and `collected_date` stay separate. A file downloaded today can hold a 2023 inventory, as Pasadena's does.

`tracking/requests.csv` has one row per request:

- `slug`, `round`, `sent_date`, `sent_via` (`email`, `portal`), `contact`, `reference_number`
- `status`: `draft`, `sent`, `acknowledged`, `extended`, `received`, `no_records`, `denied`, `closed`
- `next_action_date`, `received_date`, `file_format`, `notes`

Both files were built from the [original spreadsheet](https://docs.google.com/spreadsheets/d/1TP360PFXrhldG5Gnpfq_YrDoNDK-P6J7HUC5FT8DPJU/edit). They replace it. Populations are 2025 Census estimates. Earlier requests are logged under the round `before-2024` because the spreadsheet didn't record the year.

## Common format

Every source is converted to one GeoParquet file per place in EPSG:4326:

| Field | Required | Notes |
| --- | --- | --- |
| `place` | Yes | Registry slug |
| `source_id` | Yes | The source's ID, or a hash of location and species if it has none |
| `site_status` | Yes | `tree`, `vacant`, `stump`, `inactive` or `unknown` |
| `species_raw` | Yes | As received |
| `common_name`, `botanical_name` | No | Cleaned with a shared lookup table |
| `dbh_in`, `height_ft` | No | Numbers only. Ranges go in `dbh_raw` and `height_raw` |
| `address` | No | |
| `source_date`, `collected_date` | Yes | Copied from the registry. `source_date` can be blank |

Keep the file as received and never edit it. Published totals count trees only and report vacant sites and stumps separately.

At least 26 city files share a similar field layout, so one mapping with small variations should cover most of them.

## Checks before publishing

`core.update` runs these and `core/config/settings.yaml` has the limits. Use `--accept` to approve a held file after looking at it.

A new file replaces the published one only if it passes these checks. Otherwise the old file stays up. Once the runs are scheduled, a held file will also open a GitHub issue.

- The download has the same number of records as the server reports.
- At least 99% of points are inside the place's boundary, with a small buffer.
- The tree count is within 10% of the last version. Larger changes need a manual look.
- Source IDs are unique. Repeated points are counted and reported but don't hold a file.
- Species is filled in at about the same rate as before.

## Automated updates

One GitHub Actions workflow runs weekly:

1. Read the registry and find the sources that are due.
2. Download each one. For Esri layers with an edit date, skip the download if nothing changed.
3. Convert, check and compare with the last version by `source_id`: sites added, removed and changed.
4. Save a dated copy to S3, then update the `latest` file.
5. Rebuild the countywide file, the jacaranda file, the map data in `docs/data/` and the Mapbox tileset.
6. Update the registry and the README table.

Notes:

- `core.jacarandas` builds the jacaranda file for step 5. `tools/upload_tileset.py` uploads the Mapbox tileset. It builds the tiles first because Mapbox rejects the GeoJSON. The S3 upload is still done by hand.
- The workflow needs AWS and Mapbox credentials. `core.publish` uses the local AWS profile named in `core/config/settings.yaml`, which has to be set up on each machine.
- GitHub turns off scheduled workflows in public repos after 60 days without activity. The registry commits prevent that.
- Dated copies make it possible to report which trees the city added or removed. TreeKeeper doesn't offer that history.

## Records requests

### Process

1. `python -m tracking.draft --round 2027 --group 3` writes a letter for each city to `tracking/letters/2027/` and adds `draft` rows to `requests.csv`. Use `--slug` for single cities. Cities already logged for the round are skipped.
2. StilesBot, Matt's personal assistant, sends the letters, logs each one in `requests.csv` and watches for replies. Its instructions for this round are in `handoffs/records-requests-2027.md`, which is kept locally and not in the repo. Fees, changes to a request and disputes go to Matt first.
3. StilesBot sends a weekly summary of new files, overdue replies and decisions to make. A weekly job opens or updates one GitHub issue listing places past their target age.
4. Save the received file, fill in `source_date` and run the same conversion and checks used for live sources.

Under the California Public Records Act, an agency has 10 days to say whether it has records it will release and can extend that by up to 14 days in some cases. Set `next_action_date` to 10 days after sending. After an extension notice, use the date the city gives, or 14 days after the first deadline if it doesn't give one. Follow up twice before calling the city clerk.

### Schedule

- Group 3: every January.
- Group 4: every third year, starting in 2027. Send about 20 letters a week, largest cities first, so replies don't all arrive at once.
- Ask cities that said they have no records again in the next round. Contractors and software change.

### The letter

The template is `tracking/templates/request.txt`. The City of LA has its own, `los-angeles.txt`, which asks for the fields the public map lacks. The general letter asks for the original electronic format, any inventory a contractor holds, coordinates, species, size, condition, planting date, vacant sites, the date of the last update and an explanation of the fields.

It also asks for the city's public map or data link, if there is one. The answers may move some cities to group 2.

## Finding new live sources

Twice a year, search ArcGIS Online and city open data sites for groups 3 and 4. Only accept layers owned by the city, county or their contractor. A trial search returned student copies of a Pomona inventory and several unofficial Inglewood layers.

`service_discovery.py` guesses at server names and misses layers hosted on ArcGIS Online, where Pasadena and LA County keep theirs. Replace the guessing with an ArcGIS Online search.

## Order of work

Send the large-city requests early, since the replies take the longest.

1. Done: build `places.csv` and `requests.csv`, fix the four misplaced files, remove `municipalities/all/` and Simi Valley and correct the README counts.
2. Send the 15 letters in `tracking/letters/2027/`, for the City of LA, group 3 and Pasadena, starting Jan. 4, 2027. Find request contacts for group 4.
3. Done: fix the collectors and run the City of LA and LA County through the common format and checks with `core.update`. Still to do: upload them with `core.publish`.
4. Done: rebuild and publish the map with the current City of LA and LA County data and the corrected city files. It has 61,339 jacarandas, up from 56,920. Still to do: schedule the weekly workflow for group 1.
5. Add group 2 and convert the existing city files.
6. Send the countywide group 4 round.

The plan is working when:

- City of LA and LA County data is never more than two weeks old
- Every place collected from now on has a `collected_date`, and a `source_date` or a note saying it's unknown
- All 88 cities have been asked at least once by the end of 2027
- The jacaranda map updates without opening a notebook

## Not doing

- An API server. Static files on S3 cover the current uses.
- A separate dashboard. The README table and the weekly issue show the same information.
- A script in this repo that sends requests. StilesBot handles sending and replies.
- More directory restructuring. Remove the empty `automation/` package and use `docs/` for the map, not `web/`.
- Updates to the 2012 NGA data, which is a one-time dataset.

## Open question

- Should street trees and park trees be separate? Santa Clarita has a separate parks file, but other cities may mix them.
