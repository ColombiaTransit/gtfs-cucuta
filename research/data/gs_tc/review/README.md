# Guasimales and Tonchala source corridor review

Reconstruction run: https://github.com/ColombiaTransit/gtfs-cucuta/actions/runs/49241328964. Eight GraphHopper corridor hypotheses, of which five pass the selected anchor/order checks. Nine review entries include one unresolved historical circuit and one explicitly modern detour alternative. These are not nine independent services.

## Evidence

- Guasimales: Los Patios development plan 2004–2007, printed pages 70–71, https://repositoriocdim.esap.edu.co/server/api/core/bitstreams/e66e1437-1a3f-426a-880a-1118fc6fbcec/content. Four routes; no operating windows/headways stated. Route 2 lacks enough information to reconstruct a complete Juan Atalaya circuit. Route 1 follows Avenida 4 from Calle 19 to Calle 38; today's OSM way 39195298 is one-way southbound. The historical hypothesis fails source-road coverage (49.5% of 2.023 km within 50 m). The 11.055 km modern alternative via Avenida 5 passes anchor checks but is not the historical route and remains for review. Routes 3 and 4 (15.859 km and 13.943 km) are only single-direction hypotheses; neither complete terminal locations nor the intermediate city streets are confirmed.
- Tonchala observed trip, 20 January 2018: https://laopinion.co/cucuta/como-es-viajar-en-una-buseta-de-cucuta. Partial named sequence; reported twelve neighbourhoods, 74 minutes on one observed trip, not a headway. Candidate 17.798 km. First encounter of Buenos Aires precedes La Ermita on the calculated geometry despite requested via order; retain review status rather than silently reordering or relaxing the gate.
- Tonchala reactivation, 31 August 2024: https://laopinion.co/cucuta/en-el-barrio-motilones-tienen-nueva-ruta-de-transporte. Candidate 14.746 km; neighbourhood anchors pass. The article does not specify exact street order in the city centre or full limits of the travelled Avenida 1 segment. Only 20.8% of selected 783 m Avenida 1 source way is within 50 m; no full street verification or confirmed terminal. No present headway established.
- TC-M8 core: old relation groups 5641106/5641469 describe Bellavista–Cerro Pico–El Zulia. Historical act in the 2015 collaboration reproduction https://es.scribd.com/document/414498856/ontiveros refers to Tonchala route 7 (Resolution 107 of 21 November 2011), including La Alejandra and both directions. The 2015 temporary collaboration's 15-minute interval and 05:00–19:00 window are not applicable to an independent present-day TC-M8 service. No extension to La Alejandra is invented. Core candidates 18.161 km outbound, 18.201 km return. Coverage of the previously routed 8.387 km corridor is 98.9% and 98.6% within 50 m. Coverage of raw relation 5641469 is 98.6% and 98.4%; other TC-M8 relation 5641106 only 26.5% and 26.7%. This does not establish a complete source-aligned route or exact directional street order.

## Classification

source_screen_candidate: selected anchor proximity, first encounter order, and any explicitly required source fragment coverage pass. This is a geometric screening result, not exhaustive source street validation.
review_required: includes the historical Avenida 4 conflict, its separately labelled modern alternative, and the 2018 observed trip with ambiguous order. 
insufficient_source_anchors: historical Guasimales route 2 has no computed path.

All paths remain service_verified=false. OSM overlap reports length-weighted coverage of available unique member segments, not full service coverage or proof of common route identity. Actual stop/terminal access, operating days, current schedules and PMSS 2022 code correspondence remain open. No GTFS export.

Files: source-corridors.geojson, source-review.json, anchor-evidence.json, place-evidence.json, SHA256SUMS. Source road data © OpenStreetMap contributors (ODbL), https://www.openstreetmap.org/copyright.
