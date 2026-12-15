# Hackfinity27 speaker pack

**FloatChat • Conversational Ocean Intelligence**

Two presenters share the pitch and demonstration. The third teammate handles questions with [scientific validation](VALIDATION.md), [measured performance](PERFORMANCE.md) and [security notes](SECURITY.md) open locally. Rehearse on the same laptop and browser you will use on stage.

## Three-minute pitch

### Presenter 1 • 0:00–1:25 • Question, users and evidence

“How would you check whether a temperature reading half a kilometre below the Arabian Sea was unusual for July?

You would need the right profiles, the right depth, the right quality flags and earlier Julys from nearby waters. You would also need to know when the available history is too thin to support an answer.

Ocean researchers do this work with specialized tools and files. For a student, a coastal research team or a scientist exploring a new region, getting from a question to an auditable result can involve several separate steps.

FloatChat puts those steps into one investigation. Ask a question in plain language, see the exact observations on a globe and dive through a float profile. Every measurement can be traced to a source file.

Here is a real example. In February and July 2019, one drifting float recorded a difference of about 2.7 degrees Celsius between the medians in the upper 25 metres. We can explain which six profiles support that difference. We can also see why a result from one drifting instrument cannot tell us how an entire sea changed.

My teammate will show how FloatChat helps researchers decide what deserves a closer look.”

### Presenter 2 • 1:25–3:00 • Monitoring, architecture and impact

“OceanWatch checks observations as they enter the archive. Python compares each depth band with the same calendar month in earlier years. It gives each historical year one vote and checks whether the reference includes enough floats and years.

On July 22, at a depth of about 485 metres, our example float recorded 12.632 degrees Celsius. That reading was about 0.31 degrees above the historical median. The review flag takes us back to the measured point, the nearby reference profiles and the effect of removing individual years. We need more evidence before diagnosing an environmental event.

A researcher can turn a question into a monitoring rule, save an investigation for a colleague and export a report with reproducible filters. The language model can help select the evidence to explain. Python computes the values. A local planner keeps the core workflow available without an external model.

Our development archive contains 316 profiles from 21 floats. It includes genuine biogeochemical observations. In a narrow evaluation, 120 temperature and salinity answers matched a separate calculation from the original files. We also completed four concurrent local research workflows through PDF generation.

The next step is to validate these thresholds with oceanographers, test more regions and connect a durable monitoring service. Our goal is to make it easier for someone else to check a finding, challenge its assumptions and reproduce the result.”

## Five-minute walkthrough and recording script

Use the [local launch instructions](REPORT.md) and the exact pilot revision. Set the browser to 100% zoom. Hide personal tabs and notifications. Keep a visible title card saying **Historical demonstration • selected Argo observations**. Reopen OceanWatch from the workspace as needed.

| Time | Presenter | Screen and narration |
|---|---|---|
|0:00–0:30|1|Open Health. Show the observation dates, float counts, sparse regional windows and BGC availability. Switch to Demo → Explore the world. Rotate the globe. Explain where coverage ends.|
|0:30–1:05|1|Ask “Compare temperature in the Arabian Sea in February 2019 and July 2019 to 500 m”. Read the accepted counts, examine Compare and identify the float.|
|1:05–1:35|1|Open Ocean X-Ray. Move the depth control. Explain measured points, derived depth and the separate NOAA surface context when present.|
|1:35–2:20|2|OceanWatch → Demo → Check OceanWatch. Inspect 22 July 2019 at 475–500 m. Read the single reading count, earlier years, departure, score and sensitivity. Expand historical profiles, then open Ocean X-Ray on the reading.|
|2:20–2:55|2|Open Alerts. Preview the prefilled 50–100 m, +2 °C seasonal rule. Keep in-app delivery. Create the rule and pause it after showing the saved state. Explain why the historic reading will not send a new notification.|
|2:55–3:45|2|Demo → Investigate February vs July. Run the prefilled subsurface question. Point to the 25 m lower bound, executed steps, chart and uncertainty. The resulting analysis excludes the upper 25 m.|
|3:45–4:20|2|Show verified filters, the source count and a suggested investigation. Save to a throwaway project if desired. Do not display an invitation code or real conversation.|
|4:20–5:00|1|Open the PDF and download its recipe from the investigation result. Show the snapshot ID. Close by asking what additional floats or years would change the interpretation.|

Record at 1080p with a pause before each change of view. Capture screen and narration separately. Use the same seven transitions if filming a backup. Caption the source and archive dates, trim loading gaps only in the recording and label playback as recorded. Avoid suggesting that recorded speed is a benchmark.

## Evidence-backed judge questions

| Question | Suggested answer |
|---|---|
|What is distinctive? | A review flag can be traced from an automated screen through earlier profiles to a single underwater reading, a rule and a replayable investigation. We have no controlled ranking against other teams. |
|What did AI calculate? | Python applies QC, filters, aggregations and screening. Optional AI planning and evidence selection are constrained by schemas. The reported benchmark used the local planner. |
|How accurate is it? | 120/120 answers matched a separate file calculation on one float and three months. The suite also covers known planner and refusal cases. General and multilingual conversational accuracy need independent testing. |
|Why 3.5? | It is a conservative review cutoff on a scaled robust deviation. It needs regional calibration and multiple-testing review. It is not a probability or marine heatwave criterion. |
|Why only a 0.31 degree departure? | The matched historical medians had little spread. A small difference can score highly. A single reading calls for replication. |
|Is this live? | This demo is an archive ending in April 2024. A scheduled importer exists. Production execution of these changes has not been authorized or verified. |
|Is it global? | There are selected windows across five ocean areas. They leave extensive gaps. The system reports unsupported comparisons explicitly. |
|Can a researcher trust the BGC data? | Inspect the original adjusted value, variable mode, units and QC alongside pressure and location. One usable pH profile cannot support a regional trend. |
|What happens when a dependency fails? | A local planner and verified snapshot support the core workflow. Failed ingestion preserves the prior revision. The standalone story and exported study survive an API outage. |
|Where does my work go? | Projects, notes and rules live in the application database. The browser holds access credentials. Sharing requires a one-use code. Sensitive work requires stronger account recovery and independent security review. |
|Can it scale? | Local four-client results are in the performance report. Next test durable shared SQL storage, asynchronous workers, snapshot retention and spatial indexing under realistic staging traffic. |
|What impact have you measured? | All four scripted local research workflows completed. We have not established human time savings, adoption or benefits to operational forecasting. |

## Failure recovery

1. If Gemini is unavailable, run without provider keys. Use the exact comparison prompt or the structured controls. The bounded agent and PDF use local tools.
2. If the API is asleep, open [the standalone historical story](../hackathon/ocean-story.html) directly in a browser. It contains cached data and does not execute new searches.
3. If everything is offline, show [the historical PDF](offline/historical-comparison.pdf), [raw evidence](offline/historical-screen.json) and [recipe](offline/comparison-recipe.json). These are generated from the primary February versus July comparison, including the surface band.
4. For backup hosting, copy the source tree without credentials or private databases to a second authorized laptop. Install dependencies and rebuild the pinned pilot before the event. Use the combined FastAPI server on loopback. Verify the revision and dated example on both devices. Do not publish private project data.
