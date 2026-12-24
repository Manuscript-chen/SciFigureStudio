/* Compatibility shim: full 104-preset chart catalog now loads offline from /assets/charts_catalog.json via chart-catalog.js */

import { CHART_GALLERY, ensureChartCatalog } from "/js/chart-catalog.js";

export const ADV_CHART_GALLERY = CHART_GALLERY;
export { ensureChartCatalog };
