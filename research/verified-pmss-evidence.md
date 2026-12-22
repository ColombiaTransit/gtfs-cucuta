# Verified primary evidence, 13 December 2026

Original PDFs acquired in [run 49147984804](https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49147984804), artifact 16690492296. Diagnosis, formulation and technical annex parsed locally; scanned resolutions 149/2023 and 047/2024 inspected visually.

## Existing service, diagnosis 2022

- Table 5-11 p135: ten named operator-reported intervals, transcribed in data/pmss_2022_named_services.csv. Direction unspecified. No automatic join to the field-observed codes in table 5-12.
- Table 5-14 pp140–141: ten operator mean operating speeds, transcribed in data/pmss_2022_operator_speeds.csv; overall 16.11 km/h. Source prints "Transan"; standardized to Trasan. These are historical observations for modeling, not scheduled times. Table 5-13 uses ordinal route numbers, not stable codes.
- Table 5-5 pp122–123: 59 dispatch labels, 192 reported route counts (not unique services). Preserve original spelling variants, including Gacia/Garcia Herreros. These are not verified stop locations.
- pp119–121: passengers reported to wait at the roadside and hail buses rather than use designated stops. Los Patios had 13 signs on Avenida 10; Villa del Rosario no more than ten along the international motorway; no signs identified in El Zulia, San Cayetano or Puerto Santander. Historical behavior supports researching continuous pickup/drop-off; route-specific restrictions and current boarding rules remain to be verified.
- pp144–146: satellite terminal descriptions for Villa del Rosario (international motorway about 1 km before Simón Bolívar bridge), Puerto Santander (less than 500 m before Puente Unión), El Zulia (Calle 6 at Avenida 1), San Cayetano (around main park). No exact boarding coordinates inferred.
- pp156–157: TP01, Transpetrolea, described corridor: Cenabastos – Hospital Universitario – avenida Gran Colombia – centro – terminal – avenida Atalaya – vía El Zulia – El Zulia – San Cayetano. Return broadly follows the same corridor via puente Mariano Ospina Pérez. Historic narrative only; not a routable geometry or confirmed current service.

## Guasimales route 18 Urbana

Resolution 149/2023 pp6–7 describes a pilot modification through Niza (27.3 km, 1 h 56 min, 15–20 min intervals). Resolution 047/2024 p7 revokes that pilot and restores the route under resolution 111 of 21 December 2022. Do not use the pilot characteristics or map them automatically to a GS field code. The underlying 111/2022 is still missing. [Resolution 039/2023](https://amc.gov.co/amc/download/resolucion-039-de-2023-rechaza-el-recurso-de-reposicion/) also identifies resolution 111 but is not a substitute for its route description.

## Exact missing deliverables

Findeter technical annex PAF-AMC-C-024-2021, p5 Etapa 2 item 23 requires diagnosis cartography and a geodatabase; p24 calls for editable field databases in XLS. Diagnosis p426 names:
- Anexo C-3 Ascensos y descensos de pasajeros
- Anexo C-4 Frecuencia y ocupación visual
- Anexo C-11 Cartografía

Request these annexes and the original GeoTracker route traces (p139) rather than manually reconstructing 114 routes from low-resolution figures. The boarding/alighting survey covered 93 routes (p157).

## Corta Distancia

data/corta_distancia_map_index.csv links the 16 raster map candidates from the operator website in published order. No original KML or coordinates confirmed; map correspondence still requires individual visual review. These are research inputs, not feed shapes.

## Acquisition barriers

GIS catalogue HTTPS certificate failed verification. MITT catalogue returned 404. The AMC resolution index provides only limited links in retrieved HTML. Cross-border download yielded HTML rather than PDF. No verified current full route inventory, route-level geometries, boarding coordinates or service calendars yet. No GTFS export claimed.
