import { html } from "./dom";
import { MEASURES } from "./measures";

export const methods = html`<div class="prose">
  <h1>Methods</h1>
  <p>This project is building a near-real-time ensemble of hydrological models for the UK, on open data. The first member, an HBV-type model, now runs on past data. Nothing here is live yet.</p>

  <h2>Model</h2>
  <p>HBV is a conceptual rainfall–runoff model. Snow, soil and two groundwater stores turn daily rain, potential evaporation and temperature into river flow. Ours follows <a href="https://hess.copernicus.org/articles/16/3315/2012/">Seibert and Vis (2012)</a> with 14 parameters. One is an addition: groundwater can leave or enter the catchment.</p>

  <h2>Data</h2>
  <p>Rain (CEH-GEAR), evaporation and temperature (CHESS) and observed flow come from CAMELS-GB v2, which covers 671 catchments in Great Britain. It has none in Northern Ireland. The model is fitted to the 620 with flow on at least 80% of training days.</p>

  <h2>Calibration and testing</h2>
  <p>Each catchment is fitted separately on 1988–1997, from 16 random starts. The start that does best on 1975–1980 is kept, or the best training score where there is too little flow in those years. The years 1998–2008 are never used in fitting, so the test scores are the ones to judge the model by. Flow after 2008 is locked away for a final evaluation and is not on this site.</p>

  <h2>Measures</h2>
  <dl>${MEASURES.map((m) => html`<dt>${m.name}</dt><dd>${m.explain}</dd>`)}</dl>
  <p>No measure is enough alone. NSE can be high while low flows are far out, and KGE can hide errors that cancel, so the scorecard shows them side by side. For log NSE and flashiness, 1% of mean observed flow is added before taking logs, so that dry days count.</p>
  <p>A period is scored only where at least 80% of its days have observed flow.</p>

  <h2>Abstractions, discharges and transfers</h2>
  <p>The model does not represent water that people take out, put back, store or move between rivers. Calibration can hide those effects inside the parameters. CAMELS-GB marks catchments in the UK Benchmark Network, where flow is close to natural, so the scorecard reports them separately. The other catchments are not all heavily affected.</p>

  <h2>Known weaknesses</h2>
  <ul>
    <li>Yearly peaks are typically about 20% too low, and low flows about 25% too high.</li>
    <li>Where water crosses the catchment boundary underground, the model can fail. Costa Beck and Elmswell Beck have more runoff than rain.</li>
    <li>These scores are for gauged rivers with their own calibration. Rivers without a gauge do worse: with parameters learned from other regions, the median test NSE is 0.76 instead of 0.83. Those results are not on the map yet.</li>
    <li>The code has not yet been compared with an independent HBV.</li>
  </ul>

  <h2>Data and licence</h2>
  <p>Contains data supplied by UK Centre for Ecology &amp; Hydrology, British Geological Survey, Environment Agency, Natural Resources Wales and Scottish Environmental Protection Agency. Used under the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>. Contains Natural Resources Wales information © Natural Resources Wales and database right. © UK Centre for Ecology &amp; Hydrology. © University of Bristol. Contains Environment Agency information © Environment Agency. Derived from UK bedrock hydrogeological mapping and UK superficial productivity mapping, BGS © UKRI. Boundaries are simplified for display.</p>
  <p>Coxon, G. and others (2025). Catchment boundaries, daily and sub-daily hydrometeorological time series, groundwater level time series and attributes for 671 catchments in Great Britain (CAMELS-GB v2). NERC EDS Environmental Information Data Centre. <a href="https://doi.org/10.5285/9a46d428-958f-4ac1-86eb-94eee70c0955">doi.org/10.5285/9a46d428-958f-4ac1-86eb-94eee70c0955</a></p>
  <p>Coastline from Natural Earth. Map drawn with MapLibre, charts with uPlot.</p>
</div>`;
