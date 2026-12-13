# Sources and research gaps

## PMSS diagnosis (2022)

- Publication index: https://cucuta.gov.co/estructuracion-del-sistema-estrategico-de-transporte-publico-y-el-plan-de-movilidad-sostenible-y-segura-del-area-metropolitana-de-cucuta/
- Tomo II: https://cucuta.gov.co/wp-content/uploads/2023/02/PAF024-UT-2-GEN-INF-BIM-Informe-Etapa-II-Diagnostico-PMSS-2.2_TOMO-II.pdf
- Table 4-5: 96 routes in AMC-supplied inventory.
- Table 5-12, printed pages 136–138: 114 paired directional frequency observations. CSV transcribed from indexed PDF text; direct PDF rendering failed. TS13A outbound is paired with TC13A return in the source; retain both as printed until checked.
- Table 5-13: route travel speeds; numbering must be reconciled before joining with table 5-12.
- Section 5.3.1.7: GPS field traces collected using GeoTracker. Seek original route traces from AMC/Findeter. Annex C-1 mentioned elsewhere concerns road survey videos and is not necessarily the bus route dataset.
- SETP summary: https://cucuta.gov.co/wp-content/uploads/2023/02/Resumen-ejecutivo-SETP_compressed.pdf — proposed network, excluded from current feed unless implemented.

## Operator

- https://cortadistancia.com.co/?page_id=674 — 16 published schedule entries retrieved 2026-12-13. IDs prefixed CD-WEB are internal source-entry identifiers, not official route codes. Do not equate them to CD codes from the PMSS without a verified crosswalk. Two entries describe opposite directions of Cúcuta–San Antonio.
- First and last departures and frequency ranges are as published; operating days, time zone at cross-border endpoints, return schedules for other routes, and map geometries require confirmation.

## Next steps

1. Search AMC resolutions: https://amc.gov.co/amc/resoluciones-metropolitanas/
2. Investigate GIS catalogue: https://ide.cucuta.gov.co/ideep_datos_abiertos/
3. Inspect linked operator route map images, identify original My Maps/KML if publicly accessible, otherwise reconstruct and review.
4. Obtain current operator identities and route names, and crosswalk historic codes.
5. Establish day types and stop/continuous boarding policy; only then generate GTFS.
