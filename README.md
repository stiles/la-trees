# Los Angeles street trees

A spatial data collection of trees planted within municipal right of way in Los Angeles and parts of Los Angeles County, in `geojson` and `Esri Shapefile` formats. (Some larger cities are stored here as `csv` to avoid Github's 100MB file size restriction.)

This repository contains **1.6 million** records of individual trees in **40+** cities collected in recents years as a hobby project and during my time as a reporter at the *Los Angeles Times*. Tree records in a county the size of Los Angeles become immediately dated and incomplete after their inital collection, so I can't guarantee the accuracy or completeness of the data.

The data are used to create this interactive map showing LA's Jacaranda locations: [https://jacarandamap.com](https://jacarandamap.com). 

![](docs/images/og-image.jpg?raw=true)

The data used in the Jacaranda project is too large to store here, but it's on S3 in GeoJSON format: 

- [LA neighborhoods](https://stilesdata.com/la/la_county_hoods.geojson)
- [Jacaranda tree locations](https://stilesdata.com/jacarandas/lacounty_jacaranda_locations.geojson)
- [All LA street tree locations (caution: ~630MB)](https://s3.us-west-1.amazonaws.com/stilesdata.com/jacarandas/la_county_tree_locations.geojson). This file is from May 2024 and is older than the jacaranda file

Questions? [Email me](mailto:mattstiles@gmail.com).

## Jacaranda map

The map is a static page in `docs/`, published with GitHub Pages. To preview it, run `python3 -m http.server 8000 -d docs` and open `http://localhost:8000`.

- `docs/data/basemap.json` sets the Mapbox basemap style
- `docs/data/places.json` has the tree count and extent for each place
- `docs/data/trees.bin` has compact tree locations, used to find the closest tree

To rebuild the jacaranda data and the last two files, run:

```bash
python -m core.update los-angeles unincorporated-la-county
python -m core.jacarandas
python tools/build_map_data.py data/processed/lacounty_jacaranda_locations.geojson
```

The first command downloads the current City of LA and LA County data to `data/current/`, which isn't stored in this repo. The second combines it with the city files. Don't skip the first on a new copy of the repo, or the map will leave out the City of LA. The tree markers come from a Mapbox tileset. To update it, run `python tools/upload_tileset.py` with a new tileset name, then set that name in `docs/app.js`.

## Municipalities collected, by name

Counts are records in each file, including vacant planting sites and stumps where a city tracks them. `registry/places.csv` has the exact number of records and trees for each place, along with the age of the data where it's known. For the City of LA and LA County, the table counts the older files stored here. The registry has the current totals.

**Municipality &darr;** | Tree count | Population
---------------- | ----------: | ----------:
[Agoura Hills](https://github.com/stiles/la-trees/tree/main/data/municipalities/agoura-hills) | 5,100 | 20,330
[Alhambra](https://github.com/stiles/la-trees/tree/main/data/municipalities/alhambra) | 20,100 | 83,653
[Arcadia](https://github.com/stiles/la-trees/tree/main/data/municipalities/arcadia) | 15,600 | 56,364
[Artesia](https://github.com/stiles/la-trees/tree/main/data/municipalities/artesia) | 2,950 | 16,522
[Bell Gardens](https://github.com/stiles/la-trees/tree/main/data/municipalities/bell-gardens) | 7,000 | 42,072
[Bellflower](https://github.com/stiles/la-trees/tree/main/data/municipalities/bellflower) | 8,400 | 76,616
[Beverly Hills](https://github.com/stiles/la-trees/tree/main/data/municipalities/beverly-hills) | 27,000 | 34,109
[Burbank](https://github.com/stiles/la-trees/tree/main/data/municipalities/burbank) | 37,100 | 103,340
[Carson](https://github.com/stiles/la-trees/tree/main/data/municipalities/carson) | 22,500 | 91,714
[Cerritos](https://github.com/stiles/la-trees/tree/main/data/municipalities/cerritos) | 31,300 | 49,041
[Covina](https://github.com/stiles/la-trees/tree/main/data/municipalities/covina) | 14,600 | 47,796
[Culver City](https://github.com/stiles/la-trees/tree/main/data/municipalities/culver-city) | 16,900 | 38,883
[Diamond Bar](https://github.com/stiles/la-trees/tree/main/data/municipalities/diamond-bar) | 20,100 | 55,544
[Downey](https://github.com/stiles/la-trees/tree/main/data/municipalities/downey) | 18,500 | 111,772
[Duarte](https://github.com/stiles/la-trees/tree/main/data/municipalities/duarte) | 7,900 | 21,321
[El Monte](https://github.com/stiles/la-trees/tree/main/data/municipalities/el-monte) | 11,600 | 113,475
[El Segundo](https://github.com/stiles/la-trees/tree/main/data/municipalities/el-segundo) | 6,400 | 16,654
[Glendale](https://github.com/stiles/la-trees/tree/main/data/municipalities/glendale) | 56,000 | 203,054
[Glendora](https://github.com/stiles/la-trees/tree/main/data/municipalities/glendora) | 12,600 | 50,073
[Inglewood](https://github.com/stiles/la-trees/tree/main/data/municipalities/inglewood) | 21,800 | 109,673
[La Mirada](https://github.com/stiles/la-trees/tree/main/data/municipalities/la-mirada) | 17,000 | 48,527
[La Verne](https://github.com/stiles/la-trees/tree/main/data/municipalities/la-verne) | 11,100 | 31,063
[Lancaster](https://github.com/stiles/la-trees/tree/main/data/municipalities/lancaster) | 46,000 | 160,316
[Lawndale](https://github.com/stiles/la-trees/tree/main/data/municipalities/lawndale) | 7,900 | 32,769
[Lomita](https://github.com/stiles/la-trees/tree/main/data/municipalities/lomita) | 3,600 | 20,256
[Long Beach](https://github.com/stiles/la-trees/tree/main/data/municipalities/long-beach) | 140,000 | 462,257
[Los Angeles City](https://github.com/stiles/la-trees/tree/main/data/municipalities/los-angeles-city) | 540,600 | 3,792,621
[Los Angeles County](https://github.com/stiles/la-trees/tree/main/data/municipalities/los-angeles-county) | 96,000 | 10,100,000
[Malibu](https://github.com/stiles/la-trees/tree/main/data/municipalities/malibu) | 7,400 | 12,645
[Norwalk](https://github.com/stiles/la-trees/tree/main/data/municipalities/norwalk) | 21,400 | 105,549
[Palmdale](https://github.com/stiles/la-trees/tree/main/data/municipalities/palmdale) | 19,800 | 152,750
[Paramount](https://github.com/stiles/la-trees/tree/main/data/municipalities/paramount) | 7,800 | 54,098
[Pasadena](https://github.com/stiles/la-trees/tree/main/data/municipalities/pasadena) | 57,000 | 137,122
[Pomona](https://github.com/stiles/la-trees/tree/main/data/municipalities/pomona) | 50,000 | 149,058
[Rancho Palos Verdes](https://github.com/stiles/la-trees/tree/main/data/municipalities/rancho-palos-verdes) | 13,500 | 41,643
[Redondo Beach](https://github.com/stiles/la-trees/tree/main/data/municipalities/redondo-beach) | 13,600 | 66,748
[San Dimas](https://github.com/stiles/la-trees/tree/main/data/municipalities/san-dimas) | 10,400 | 33,371
[San Fernando](https://github.com/stiles/la-trees/tree/main/data/municipalities/san-fernando) | 9,500 | 23,645
[San Gabriel](https://github.com/stiles/la-trees/tree/main/data/municipalities/san-gabriel) | 9,900 | 39,718
[San Marino](https://github.com/stiles/la-trees/tree/main/data/municipalities/san-marino) | 9500 | 13147
[Santa Clarita](https://github.com/stiles/la-trees/tree/main/data/municipalities/santa-clarita) | 112,000 | 210,888
[Santa Fe Springs](https://github.com/stiles/la-trees/tree/main/data/municipalities/santa-fe-springs) | 8,700 | 16,223
[Santa Monica](https://github.com/stiles/la-trees/tree/main/data/municipalities/santa-monica) | 35,200 | 89,736
[South Gate](https://github.com/stiles/la-trees/tree/main/data/municipalities/south-gate) | 20,900 | 94,396
[South Pasadena](https://github.com/stiles/la-trees/tree/main/data/municipalities/south-pasadena) | 11,400 | 25,619
[Temple City](https://github.com/stiles/la-trees/tree/main/data/municipalities/temple-city) | 9,000 | 35,558
[Walnut](https://github.com/stiles/la-trees/tree/main/data/municipalities/walnut) | 3,000 | 29,172
[West Hollywood](https://github.com/stiles/la-trees/tree/main/data/municipalities/west-hollywood) | 9,000 | 34,399
[Whittier](https://github.com/stiles/la-trees/tree/main/data/municipalities/whittier) | 27,800 | 85,331

## Sources

Records collected from municipalities via the [California Public Records Act](https://en.wikipedia.org/wiki/California_Public_Records_Act) or official open-data portals. Population via the US Census Bureau.

## NGA data

This repository also includes a script to access historical geospatial data from the National Geospatial-Intelligence Agency for Los Angeles, as of 2012. The dataset has 8.9 million trees in and around the city — part of a 130-plus city series that captured 3D trees (and buidings). Each record includes spatial coordinates and associated attributes, such as height in meters. The data is derived from imagery, not a census, so it doesn't include species.

The records were intially hosted on a legacy USGS server that experience timeouts and slower response times. After I inquired about this issue, the agency unfortunately took the data down. I had already downloaded and processed the Los Angeles data, adding features such as neighborhood or city name. It's now stored on S3 as [GeoJSON](https://stilesdata.com/trees/los-angeles/combined_trees_converted.geojson) (1.6GB) and [GeoPackage](https://stilesdata.com/trees/los-angeles/combined_trees.gpkg) (1 GB).

Much of the overall city series (including the buildings features for each) is also now [stored](https://www.arcgis.com/apps/mapviewer/index.html?url=https://services.arcgis.com/QCty4ZXRXx9qyVVL/ArcGIS/rest/services/NGA_Historic_3D_Buildings_And_Trees_DatasetCatalog/FeatureServer&source=sd) by an Esri employee working on [fascinating 3D scenes](https://www.arcgis.com/home/webscene/viewer.html?webscene=5a4cf99d91d542fdbbef773135d1da3b).

## Treekeeper

The City of Los Angeles uses [TreeKeeper](https://www.davey.com/consulting/urban-forestry-consulting/treekeeper/) software to manage its street tree inventory, with more than 920,000 records that have a location and species (`tree_common`). About 663,000 are identified as trees. The rest are mostly vacant planting sites and stumps. The city's WFS service has these records in one layer, `streetsla_UFDSpeciesLabel`.

To download and check the latest version, install `requirements.txt` and run:

```
python -m core.update los-angeles
```

This converts the locations from California State Plane Zone V to latitude and longitude, checks the result against the last version and saves it to `data/current/`. The same command works for `unincorporated-la-county`. Sources are listed in `core/config/sources.yaml`.

`python -m core.publish los-angeles` uploads GeoJSON, shapefile, geodatabase and Parquet files to S3. Add `--dry-run` to build them without uploading.

Download from S3 (current as of May 3, 2026): [Shapefile](https://stilesdata.com/trees/los-angeles/la_street_trees_shp.zip), [GeoJSON](https://stilesdata.com/trees/los-angeles/la_street_trees_latlon.geojson), [GDB](https://stilesdata.com/trees/los-angeles/la_street_trees_gdb.zip).

## Etc.

Numerous other cities in LA County store their tree inventories in Esri services, including:

- [Beverly Hills](https://opendata-hub.beverlyhills.org/datasets/fdf9005441a947a482175f7e5e0f3762_1/about)
- [Pasadena](https://services2.arcgis.com/zNjnZafDYCAJAbN0/ArcGIS/rest/services/Street_ROW_Trees/FeatureServer/0/)
- [Santa Monica](https://gis.santamonica.gov/server/rest/services/Trees/FeatureServer/0/)
- [Long Beach](https://data.longbeach.gov/explore/dataset/tree-inventory/table/?flg=en-us&sort=species)
- [Unincorportated LA County](https://lacounty.maps.arcgis.com/home/item.html?id=b61715f22a944b27baa8a53d0621098e)
- [Maring del Rey (managed by LA County Beaches & Harbors)](https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/Marina_del_Rey_Trees_Managed_by_LA_County_Beaches_and_Harbors_/FeatureServer/0)

And researchers have posted other potentially fruitful repos:

- US Department of Agriculture: Raw urban street tree [inventory data](https://www.fs.usda.gov/rds/archive/Catalog/RDS-2017-0010) for 49 California cities
- Urban Forest Ecosystems Institute, Cal Poly: California [urban forest inventory](https://lookerstudio.google.com/reporting/880d448d-de26-48d3-b563-0c6317e456e4/page/jWHKB)