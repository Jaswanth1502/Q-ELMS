# Reference data

`andhra_pradesh/` holds real places. It is built by `scripts/build_andhra_pradesh.py`.

| Content | Source | Terms |
|---|---|---|
| Polling station names, numbers and positions | Election Commission of India, [Polling Station Locations](http://psleci.nic.in/), as collected in April 2017 in [IndianPollingStations](https://github.com/aaronrudkin/IndianPollingStations) (commit `22400cd`) | The collection states no licence |
| Borders of the 28 districts since 31 December 2025 | OpenStreetMap contributors, through [indiagisdata](https://github.com/arjunaraoc/indiagisdata) (commit `2eb0872`), simplified | ODbL 1.0 |
| Villages and towns | [GeoNames](https://www.geonames.org/) | CC BY 4.0 |
| Names of the mandals and some town positions | Wikipedia, [List of mandals of Andhra Pradesh](https://en.wikipedia.org/wiki/List_of_mandals_of_Andhra_Pradesh) | CC BY-SA 4.0 |
| Electors in the state, 22 December 2026 | Final roll of the Chief Electoral Officer, [reported by ThePrint](https://theprint.in/india/ceo-publishes-final-electoral-roll-for-andhra-with-3-78-cr-voters/3133480/) | Facts |
| Electors by district | [Net a Kaun](https://netakaun.com/en/andhra-pradesh/ap-voter-list-2026), an independent site that adds up published figures; the sum is one below the state total | Facts |
| 50,330 polling stations, at most 1,200 electors each | [Deccan Chronicle](https://www.deccanchronicle.com/southern-states/andhra-pradesh/ap-polling-stations-total-50330-after-reset-1976646), 4 August 2026 | Facts |

## What is real and what is not

* **Real:** station positions (as of 2017), district borders, village positions, electors of the state and districts.
* **Estimated:** voters of a voter zone. No open source gives them, so a zone counts the state average (37,810,059 /
  50,330 = 751) for each of its stations.
* **Stand-in:** 76 mandal towns more than 5 km from any published station position. They are marked on the map and
  are never used for planning.
* **Missing:** the positions cover 146 of 175 constituencies and 31,173 of today's 50,330 stations. Stations opened
  or moved since 2017 are not included.

A voter zone is the village or town a station belongs to: a place with the same name within 3 km (8,959 sites),
otherwise the nearest place within 2 km (7,607), otherwise the station itself (3,298).
