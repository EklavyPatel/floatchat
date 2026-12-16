// The same topic IDs drive links, contextual help and the local search index.
export const topics=[];
function guide(id,group,title,keywords,intro,steps,read,action,related){
  topics.push({id,group,title,keywords,intro,steps,read,action,related});
}

const basics='First steps', water='Measurements', results='Maps & results', watch='OceanWatch', work='Research tools';
guide('start',basics,'Read your first ocean profile','start here getting started beginner argo float readings how to use floatchat data',
  'An Argo float is a drifting instrument. On one trip through the water it measures conditions at several depths. That set of readings is a profile.',[
    'Open Search and enter a float number, such as 2902269. You can also search for a place or measurement.',
    'Open a match. Check the date and location before looking at the depth.',
    'Choose Profile and follow the dots down the chart. Each dot is a measurement at a specific depth.'
  ],'One float can make many profiles. A thousand readings from one float still describe only the places and times it sampled.',
  'Search observations',['story','search','profile','missing']);

guide('search',basics,'Search for ocean data','search feature all find data readings sarch lookup sample wmo shortcuts ctrl k',
  'Use Search to find measurements across the archive. The search box in Docs only finds instructions.',[
    'Choose Search beside Filters, or close Docs and press Ctrl+K or ⌘K.',
    'Try “pH South Pacific”, “salinity July 2019” or a float ID. Add a parameter filter to narrow the results.',
    'Choose Open at the depth shown on a card. The map and results change to that profile.'
  ],'Each card shows one example depth. The same profile may have measurements at many other depths. Clear a filter or remove a place name if the list is empty.',
  'Open Search',['missing','bgc','filters']);

guide('ask',basics,'Ask the ocean assistant','chat question ai gemini voice microphone hindi english tamil gujarati language limited mode',
  'Ask a question in everyday language. FloatChat uses it to choose filters, then calculates results from the selected observations.',[
    'Choose a language beside the question box. Type your question or use the microphone if your browser allows it.',
    'Try “Compare temperature in the Arabian Sea in February and July 2019 to 500 m”. Send the question.',
    'Check the dates, depth and area in the applied filters. Use Explain chart for help reading a result.'
  ],'Limited mode understands a smaller set of questions. Try Filters if a request is unclear. Keep personal information out of questions sent to a model.',
  'Open assistant',['voice','filters','compare','sources']);

guide('missing',basics,'Why is there no reading?','no data no reading no sample missing blank empty unavailable sensor not found no results zero gaps',
  'A blank means FloatChat has no usable measurement for that selection. It does not mean zero.',[
    'Check the measurement, location, date and depth. A float that measured temperature may have no oxygen sensor.',
    'Try Find BGC data for oxygen, nitrate, pH, backscatter or chlorophyll. Start without a region.',
    'In OceanWatch, choose All observations and Apply to include profiles without enough history.'
  ],'“Insufficient baseline” means a measurement exists, but there is too little comparable history or variation to judge how unusual it is.',
  'Find BGC data',['bgc','baseline','sources']);

guide('filters',basics,'Choose dates, depths and areas','filters history latest month date range variable region time utc wmo group b',
  'Filters define which observations count in your results. A place with many profiles in one month may have none in another.',[
    'Use History to find sampled months, or draw an area on the map and choose Apply area.',
    'Open Filters. Choose a variable, start and end dates, then shallow and deep limits in metres.',
    'Leave Float WMO blank to include all floats. Choose Run filters and check the new counts.'
  ],'UTC is the common clock used for dates here. WMO is the float’s identification number. A cycle identifies one sampling trip by that float.',
  'Open Filters',['map','compare','health']);

guide('story',basics,'Homepage and Ocean story','home homepage start here globe opening screen beneath surface ocean story tutorial earth landing',
  'The opening story follows one float in the Arabian Sea. It compares six profiles collected in February and July 2019.',[
    'Choose Explore the depths. Switch between Temperature and Salinity.',
    'Press Play or drag the depth slider. Each step moves 25 m deeper. Compare both months at the same depth.',
    'Use Back to Earth to return. Start here offers a choice of activities. Ask FloatChat opens the main workspace.'
  ],'July minus February tells you how the months differ. A positive number means the July value was higher. The story uses one drifting float, so the change cannot represent the whole sea.',
  'Open Ocean story',['start','ask','demo']);

guide('workspace',basics,'Workspace, phone and dark mode','navigation mobile device theme night light dark reset new analysis restore previous expand collapse phone tablet workspace settings',
  'Use the workspace to ask questions, see the map and check the numbers below it. On a phone, use the Ask, Results and Data buttons to move between views.',[
    'Use the moon or sun button to switch colours. On a wide screen, collapse the conversation for more map space.',
    'Drag the handle below the map to resize it. Expand the map for a larger view and press Escape to leave it.',
    'Use Restore previous when available to revisit the last analysis. Export anything important before choosing New analysis, which clears the conversation.'
  ],'Docs explains controls. Search finds measurements. Data sources traces the active result to its original records. You can return to Docs from the question mark beside the result title.',
  'Go to workspace',['map','ask','export']);

guide('voice',basics,'Voice and languages','speak audio listen microphone dictation languages hindi gujarati tamil english translation multilingual',
  'You can type or dictate a question. The question box and the spoken summary each have their own language selector.',[
    'Choose English, Hindi, Gujarati or Tamil beside the question box. Select the microphone and allow access if prompted.',
    'Review the words that appear. Check numbers, units and dates before sending.',
    'To hear a summary, open Scientist with a result selected. Choose a language and press Listen. Press Stop to end playback.'
  ],'Speech recognition and available voices depend on your browser and device. Type instead if the microphone is missing. Language support applies to selected questions and summaries. The full interface is in English.',
  'Open question box',['ask','scientist','connection']);

guide('connection',basics,'When the workspace will not load','network slow server waking up offline blank map webgl loading failed error stuck retry connection unavailable',
  'A saved story can appear before the data service is ready. A loading message means the app is still waiting for the archive.',[
    'Wait for the archive date and profile count. If an error appears, use Reload workspace when your connection returns.',
    'If the globe is unavailable, try 2D Map. For a missing measurement, check the date, area and depth filters.',
    'If the assistant shows Limited mode, use Search and Filters. Once loaded, these guides can be searched without contacting the data service.'
  ],'A slow connection and an empty result are different. When a search completes with zero readings, widening the filters can help. Reloading can discard unsaved work.',
  'Go to workspace',['missing','map','ask']);

guide('units',water,'Temperature, salt and depth','units degrees celsius °c salinity salt psal psu temp pressure pres dbar pss 78 meters metres teos',
  'Temperature tells you how warm the water was. Practical salinity describes how salty it was. Depth tells you where the reading was taken.',[
    'Open Research lab and choose Water column. Select a profile with a date and float number.',
    'Move the sample slider. Read temperature in °C and practical salinity on the PSS-78 scale.',
    'Compare two depths within that profile. Use Temperature × salt to see how both properties vary together.'
  ],'A higher salinity value means saltier water. The float measures pressure in decibars (dbar). FloatChat uses pressure and latitude to estimate depth in metres.',
  'Open water column',['profile','bgc','table']);

guide('bgc',water,'Oxygen, nitrate, pH and particles','biogeochemical bgc oxygen acidity nutrients meaning particles doxy nitrate ph acidity chlorophyll chlorophyll-a chlorophyll chla backscatter bbp700 nutrients sensors algae',
  'Some floats carry extra sensors. BGC is short for biogeochemical data, the measurements that help us study ocean chemistry and life.',[
    'Open Find BGC data in Research lab. Choose one measurement, such as dissolved oxygen.',
    'Open a matching profile. Check the depth and date on the selected reading.',
    'Look for another reading at the same depth before comparing two properties.'
  ],'Oxygen and nitrate use µmol/kg, the amount per kilogram of seawater. Chlorophyll-a and backscatter can help you study life and particles in the water. Neither gives an exact count of organisms.',
  'Find BGC data',['missing','units','watch']);

guide('map',results,'Map, globe and 3D Region','globe 3d region horizontal slice 2d map draw area rectangle polygon nearest floats coordinates zoom',
  'The map shows where floats sampled water. A horizontal slice lets you compare observations around one depth across an area.',[
    'Drag the globe to turn it, or use 2D Map. Select a marker to check a profile or choose Nearest floats and a location.',
    'Choose Draw area, Polygon or Coordinates. Finish the boundary and choose Apply area.',
    'Open 3D Region. Rotate the view, move the depth slider and select a point to inspect its float.'
  ],'The slice shows sampled locations. Gaps mean there are no accepted samples there at the selected depth. Depth is stretched on screen to make layers easier to see.',
  'Show the map',['track','filters','profile','xray']);

guide('profile',results,'Profile chart','read chart graphs profile graph vertical curve x y axis depth reading data point',
  'A profile shows how a property changes from shallow water down to deeper water. Read the depth scale from top to bottom.',[
    'Open Profile in Results. Check the variable and the unit next to the chart.',
    'Choose a float and date if several profiles are available. Select a point to read its value and depth.',
    'Follow the same profile deeper. Compare values at two measured levels.'
  ],'Horizontal position on the chart shows the measurement value. If the curve moves left as you go down, values are decreasing on a scale that increases to the right.',
  'Show Profile',['units','compare','xray']);

guide('compare',results,'Compare two groups','compare comparison median average difference typical group a b 2 two months places regions dates bins',
  'Compare puts two groups side by side at the same depth. A median is the middle value after sorting the readings.',[
    'In Filters, enable Compare. Set Group B dates and choose a second area or keep the same area.',
    'Run filters and choose Compare. Select one depth band, such as 50–75 m.',
    'Read both medians and check how many profiles and floats contributed to each group.'
  ],'FloatChat finds the middle reading in each profile, then the middle of those profile values. This gives each sampled profile one vote. A hollow marker warns that coverage is sparse. Show B − A gives the second group minus the first where both have enough samples.',
  'Show Compare',['filters','time','sources']);

guide('time',results,'Depth over time','ocean time machine history play dates animation timeline heatmap change months seasons',
  'Follow one depth through different dates. This helps separate changes over time from changes between shallow and deep water.',[
    'Select a date range that contains more than one profile. Open Depth over time.',
    'Use the colour scale to read the measurement in each cell. Select a cell to inspect it.',
    'In Time Machine, choose a depth band and press Play dates. Pause to check a particular date.'
  ],'Empty cells are missing samples. Check the locations and float IDs before calling a change a trend. Different dates may cover different places.',
  'Show Depth over time',['compare','health','events']);

guide('table',results,'Table and individual readings','table columns raw adjusted level row quality pressure cycle measurement',
  'The table lets you check individual measurements behind a chart. Several rows can come from a single trip by one float.',[
    'Choose Table in Results. Read the explanation of the first row.',
    'Match the float ID, cycle and date. Then compare depth, value and unit across rows.',
    'Use the column guide and Sources to check the quality flags and the original file.'
  ],'Raw is the instrument reading. Adjusted means a correction has been applied. Compare values in the same unit, with the same quality policy.',
  'Show Table',['units','sources','export']);

guide('sources',results,'Sources and quality checks','sources citation doi qc quality flag strict delayed argo gdac netcdf teos 10 provenance',
  'Sources traces an analysis back to the original Argo files. QC means quality control, a check on whether a reading is usable.',[
    'Choose Sources. Record the archive version, float ID and original file name.',
    'Check the quality setting in Filters. Strict requires flag 1 for location, time, pressure and the measurement.',
    'Use Delayed mode to restrict the search further to delayed processing. Expect fewer results.'
  ],'For core data, real-time mode uses raw values. Adjusted and delayed modes use adjusted values. A quality flag of 1 means the reading passed the selected checks. It still has measurement uncertainty.',
  'Show Sources',['table','missing','export']);

guide('history',results,'History and latest month','calendar month year past history archive latest newest update data freshness',
  'The History calendar shows which months have profiles. The Latest button takes you to the most recent month in this archive.',[
    'Choose History near Filters. Pick a year and a month with available profiles.',
    'Optionally choose a second month under Compare with, then select Explore observations.',
    'Check the new area and dates. History searches across archived locations and floats. Use Filters to narrow the result again.'
  ],'A calendar count includes profiles with usable dates and positions. Some may lack the measurement you selected. Latest refers to the newest archived observation, even if it was measured earlier.',
  'Open History',['filters','compare','time']);

guide('track',results,'Track a float on the map','track trajectory path route movement drift location nearest floats nearest to point cluster marker wmo coordinates',
  'A float track connects places where the instrument reported its position. Use it to see whether two profiles came from different places.',[
    'Select a marker. If it represents several profiles, zoom to the cluster or pick a float and cycle.',
    'Choose Float track in the profile details. For playback use Replay float track in Ocean X-Ray.',
    'To search around a place instead, choose Nearest floats and select a point. Check the age of each reported position.'
  ],'A track needs at least two reported positions. Replay splits gaps longer than 45 days. The line does not show every underwater movement or guarantee the float is still there.',
  'Show the map',['map','xray','profile']);

guide('watch',watch,'OceanWatch anomaly map','oceanwatch ocean watch anomalies anomaly detection unusual review high severity markers dashboard timeline',
  'OceanWatch looks for readings that stand out from earlier years at a similar place, month and depth. An unusual result is a reason to look closer.',[
    'Pick a measurement and region. Set depths in steps of 25 m and choose Apply.',
    'Select an amber marker for Review or a coral marker for High. Teal includes other observations. The map shows one page of profiles at a time.',
    'Choose a date from the profile timeline, then choose a depth band. Try Explain evidence or Investigate in Ocean X-Ray.'
  ],'One profile can have several flagged bands. The list shows its strongest match. “Measured” is when the float sampled the water. “First indexed” is when the archive recorded it.',
  'Open OceanWatch',['baseline','health','alerts']);

guide('baseline',watch,'What does a review flag mean?','seasonal baseline anomaly robust score mad insufficient baseline high flag anomaly deviation historical median orange departure sensitivity uncertainty',
  'A departure is the measured value minus the usual value for that season. A positive temperature departure means warmer water. A negative one means cooler water.',[
    'Choose a profile on the OceanWatch timeline. Read the selected depth band and the number of readings.',
    'Compare the orange point with the earlier years. Open Matched historical profiles to check the dates and float IDs.',
    'Check the robust score. Its size measures how unusual the difference is compared with the usual variation. Review starts at 3.5 in either direction and High starts at 5.'
  ],'OceanWatch checks the same month and depth band within 150 km. It needs at least five earlier years, three floats and measurable variation. The sensitivity range shows what happens when one year is left out.',
  'Inspect OceanWatch',['watch','missing','xray']);

guide('health',watch,'Health and archive coverage','ocean health dashboard freshness sync last update latest new active floats trends monthly profiles bands assessed',
  'Health shows which observations exist, where they came from and how recently the archive was updated.',[
    'Choose a parameter, region and depth range. Press Apply.',
    'Open Monthly values and profile counts to check how many profiles support each point.',
    'Check Regional coverage and the latest successful sync. Compare the latest measurement date with the publication date.'
  ],'Bands assessed counts depth ranges with enough history to compare. Active floats counts floats with recent measurements across the archive. A change in where floats sampled can change the monthly median.',
  'Open Health',['watch','time','missing']);

guide('alerts',watch,'Set a research alert','alerts alert notifications create set rules notify threshold pause delete inbox email telegram cooldown',
  'A rule describes a reading you want to hear about. For example, watch for water more than 2°C warmer than usual between 50 and 100 m in the Arabian Sea.',[
    'Open Alerts. Use the example sentence and choose Preview rule, or fill in the fields yourself.',
    'Choose Seasonal departure to compare with the usual value. Choose Absolute value for a fixed threshold. Check the direction, units and region.',
    'Choose an in-app cooldown and Create rule. Use the saved rules to edit, pause or delete it. Check Inbox for matches.'
  ],'Sign in before saving for scheduled monitoring. Guest rules are temporary. Each 25 m band is checked separately. The cooldown limits repeats across archive updates. Open Alerts to read your account inbox.',
  'Open Alerts',['baseline','projects','health']);

guide('xray',work,'Ocean X-Ray and Scientist','ocean xray x ray dive underwater 3d scientist water layers research pdf',
  'Ocean X-Ray lets you follow one profile underwater. Scientist summarizes evidence for your current analysis.',[
    'Open Ocean X-Ray from a result with measurements, or choose Investigate in Ocean X-Ray on a watch observation.',
    'Pick a profile and measurement. Use Dive or the slider to change depth. Rotate the scene and inspect a dot.',
    'Read depth, value, unit and quality flag together. Open Ocean scientist for an explanation or Research PDF.'
  ],'The dots mark sampled levels. Sideways spacing shows the measured value. The float did not necessarily travel along that path.',
  'Open Ocean X-Ray',['profile','surface','scientist','export']);

guide('surface',work,'Surface and underwater temperature','surface satellite sea sst noaa oisst difference argo temperature underwater comparison pairs',
  'Surface pairs a daily NOAA surface temperature estimate with an Argo reading on the same day. NOAA combines satellite and in-water observations.',[
    'Choose a target depth, such as 100 m. Find the date and actual measured depth on a card.',
    'Read Argo − surface. A negative number means cooler water at the measured depth.',
    'Check how far the grid centre is from the float, then choose Dive to inspect the measurement.'
  ],'The grid centre must be within 25 km. The matched depth must be within 10 m or 5% of the target, whichever is larger. Time and location can also affect the difference.',
  'Compare surface readings',['xray','units','missing']);

guide('lab',work,'Research lab and seabed core','research lab water column marine soil sediment sand silt clay seabed temperature salt core iodp',
  'The lab shows water samples from floats and a separate sediment record from one drilling site in the Arabian Sea.',[
    'In Research lab, choose Water column and move the sample slider.',
    'Try Temperature × salt to compare measurements at the same level.',
    'Open Seabed core and choose a layer. Check the site and source before using the description.'
  ],'The sediment evidence comes from IODP Site U1456. Changing the water profile does not move the drilling site. Argo floats measure seawater.',
  'Open Research lab',['units','bgc','sources']);

guide('investigate',work,'Run an investigation','investigate research agent scientific question findings report ai pdf recipe',
  'Investigate checks a focused question against your active dates and region, then presents a chart, evidence and limitations.',[
    'Set the dates and place in Filters first. Open Investigate and review the selected groups.',
    'Enter your question or use the example. Choose Run investigation.',
    'Check how many bands could be assessed. Review the limits, then choose Research PDF or Reproducible recipe.'
  ],'A flag on one profile cannot establish a regional trend. Check nearby profiles and other years before drawing a wider conclusion.',
  'Open Investigate',['baseline','projects','export']);

guide('projects',work,'Save and share a project','project workspace save bookmark log in sign in account invite collaborator notes private export json personal preferences defaults language',
  'Projects keep notes, filters and optional conversations together. Guest projects belong to this browser. A signed-in account has a separate collection.',[
    'Open OceanWatch → Projects. Continue as a guest or sign in to save across devices. Confirm your email when creating an account. Enter a project title and choose Create.',
    'Add a note, choose whether to include the conversation or a selected watch band, then Save current investigation.',
    'Choose Personalize your workspace to set language and OceanWatch defaults after signing in. Use Export project JSON for a copy. Owners can invite viewers or editors under Manage access.'
  ],'Guest work can reset on redeploy. Signing in opens a separate collection. Reloading signs you out. Sign in again to retrieve saved work. Invitations expire after 24 hours and access lasts 30 days.',
  'Open Projects',['export','watch','investigate']);

guide('events',work,'Historical events','events el nino el niño before during after historical advisory dates 2019',
  'Events opens Arabian Sea temperature observations around the 2019 El Niño advisory period.',[
    'Read the linked NOAA references for the dates.',
    'Choose Before, During or After to load one period into the workspace.',
    'Compare similar depths and check the number of observations for each period.'
  ],'The dates mark advisory windows. A change during one of these windows does not show that El Niño caused it.',
  'Open Events',['time','compare','baseline']);

guide('upload',work,'Upload a CSV profile','upload import data own file dataset csv format spreadsheet template columns units qc',
  'Inspect one profile from your own spreadsheet. Your file is sent to the server for a temporary summary and kept separate from the Argo archive.',[
    'Save a UTF-8 CSV with the header depth_m,variable,value,unit. Use one measurement per row. Remove private details first.',
    'Open Format and supported units. Match each code with its exact unit, such as TEMP with °C. A qc column is optional.',
    'Choose a file up to 130 KB and 3,000 rows. Select Inspect profile. Check the included and excluded counts.'
  ],'The chart goes deeper as you move down. The median summarizes the included rows. FloatChat labels uploads unverified and leaves them out of AI answers and alerts.',
  'Open Upload',['units','table','sources']);

guide('export',work,'Export data or a PDF report','export download data csv pdf png chart report netcdf recipe json reproduce files',
  'Export saves the active analysis so you can inspect the numbers or share the method behind a chart.',[
    'Check filters and units. Choose Export above the results. If it is hidden in Research lab, switch to Table.',
    'Choose PDF for a report, PNG for a chart, or CSV for spreadsheet rows. Check whether you are exporting all rows or a selection.',
    'Save the analysis recipe and archive version too. The recipe records the settings needed to repeat the analysis.'
  ],'PDF requires readings with a single unit. The recipe does not include the original data files. Repeating an analysis requires access to the same archive version.',
  'Open Export',['projects','sources','investigate']);

guide('demo',work,'Follow the guided demo','demo tour beginners presentation start here walkthrough historical example',
  'The demo follows a historical Arabian Sea investigation. It shows how to go from a question to a report.',[
    'Open Demo and choose a step. Begin with the globe and the February and July 2019 comparison.',
    'Return to OceanWatch and choose Demo after each workspace step. Inspect the July 22 profile at 475–500 m.',
    'Check the sources before generating a PDF. Use Start guided tour for a shorter walk through your current results.'
  ],'The example uses earlier measurements. The archive can change as more observations arrive, so check the version and date before quoting a result.',
  'Open Demo',['start','baseline','export']);

guide('scientist',work,'Scientist, student mode and presenting','scientist explanation student mode briefing presentation full screen present historical check ai language',
  'Scientist explains your current analysis. Use it to distinguish measurements from possible explanations before presenting your results.',[
    'Choose Scientist below the map. Turn on Student mode for a simpler summary. Check the number of profiles and floats.',
    'Choose a depth band under Historical check. Use Inspect screened profile when available to open its measured levels.',
    'Use Present for a larger view or Research PDF to download the report. Include the limits when sharing a finding.'
  ],'A possible explanation is a hypothesis. Check the dates, sample locations and historical evidence before deciding whether it fits.',
  'Open Scientist',['voice','xray','baseline']);

// Match common questions as well as short parameter codes without a server request.
const ignore=new Set('a an are at can do does for from get how i in is it mean means me my of on open or please the this to use what where why with you'.split(' '));
function words(s){
  const tokens=s.toLowerCase().normalize('NFKD').replace(/\p{M}/gu,'').match(/[\p{L}\p{N}]+/gu)||[];
  return tokens.map(word=>word.length>3&&!ignore.has(word)&&word.endsWith('s')&&!word.endsWith('ss')?word.slice(0,-1):word);
}
const index=topics.map(topic=>({
  topic, id:words(topic.id).join(' '), title:words(topic.title), aliases:words(topic.keywords),
  body:words([topic.intro,...topic.steps,topic.read,topic.action].join(' '))
}));
export function findTopics(input){
  const terms=[...new Set(words(input).filter(w=>!ignore.has(w)))];
  if(!terms.length)return topics;
  const matches=[];
  const phrase=terms.join(' ');
  for(const {topic,id,title,aliases,body} of index){
    let score=0;
    for(const term of terms){
      const points=title.includes(term)?14:aliases.includes(term)?10:
        title.some(w=>w.startsWith(term))?7:aliases.some(w=>w.startsWith(term))?5:
        body.includes(term)?2:term.length>2&&body.some(w=>w.startsWith(term))?1:0;
      if(!points){score=0;break;}
      score+=points;
    }
    if(score){
      if(id===phrase)score+=24;
      if(title[0]===terms[0])score+=4;
      matches.push({topic,score});
    }
  }
  return matches.sort((a,b)=>b.score-a.score).map(m=>m.topic);
}
