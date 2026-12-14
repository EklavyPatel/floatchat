# FloatChat | Five-minute rehearsal

Suggested team name — BlueDepth. The two presenters cover the pitch. The third teammate leads Q&A. Rehearse to finish in 4:40, leaving 20 seconds for screen switching. For a three-minute slot, cut slide 2 to one sentence and use slide 5 instead of going live.

## Presenter 1 · 0:00–0:35 · Slide 1

“We’re Team BlueDepth. Imagine you’re studying the Arabian Sea. You’ve heard that July is warmer than February. How deep does that difference go? And if I give you a number, can you find the instrument that measured it? We built FloatChat so a student can ask the question and a researcher can check the answer.”

## Presenter 1 · 0:35–1:15 · Slide 2

“Argo floats drift through the ocean, collecting measurements at different pressures. One vertical series is called a profile. A single float can send many profiles. Answering our question usually means finding the right files, checking quality flags, matching depths and plotting two periods. Our first users are students in oceanography labs. Their instructor needs to see exactly how they reached a conclusion.”

## Presenter 1 · 1:15–1:55 · Slide 3

“Here’s the actual question. Compare February and July 2019 temperatures in the Arabian Sea down to 500 metres. Gemini interprets that request. We show the selected area, months, variable and depth so the user can correct them. Python checks the measurements and calculates the numbers. Now you can ask for salinity without repeating the whole question.”

Handoff — “Let’s see what one real float recorded and how we checked it.”

## Presenter 2 · 1:55–2:35 · Slide 4

“Depth increases downward. Each dot summarizes a 25-metre band. At the top, February is about 25.55 degrees Celsius and July about 28.25. That’s a difference of roughly 2.7 degrees. Look at how close the curves are near 500 metres. We used 239 temperature readings, but they came from just six profiles of one drifting float. We can describe this sample. We can’t infer a regional climate trend.”

## Presenter 2 · 2:35–4:05 · Live site and slide 5

1. Switch to the prepared Ocean scientist tab. Show the two periods, the counts and Historical check. Say “Now I’ll change the question. Was one July profile unusual compared with earlier Julys nearby?”
2. Choose 475–500 m. “The selected profile measured 12.632 degrees. The historical median is 12.321. This difference looks small, so why flag it? Earlier yearly values were tightly clustered. The score just crosses our review threshold.”
3. Click Inspect screened profile. Pause on 484.564 m. “This is the individual observation. We can trace it to float 2902269 on 22 July 2019. The flag tells us where to investigate. It cannot tell us the cause.”
4. Show the prepared PDF. If time allows, switch to the second tab and ask “Now show salinity for the same area.” Point out the unchanged filters and 236 accepted readings. If the network stalls for five seconds, use slide 5 and move on.

## Presenter 2 · 4:05–4:40 · Slide 6

“FloatChat connects a question, a depth chart, a source measurement and a report. Our next step is a classroom trial. We’ll compare the time and accuracy of finding the same source reading with and without FloatChat. We’re looking for oceanography educators to pilot the exercise. Our teammate will take your questions.”

## Before going on stage

- Open https://floatchat-ocean-nine.vercel.app/ several minutes early. Select Workspace on the opening story. Use Run research demo, wait for the note, open Ocean scientist and download Research PDF. Keep it open locally.
- Check the reference periods and the 475–500 m result. Archive updates may change results. Say what the current screen shows. The deck records the 14 December 2026 check.
- In a second tab prepare the temperature comparison for the follow-up. Close notifications. Keep the slides and the Q&A sheet offline. Avoid relying on microphone permissions.
- Keep ocean-story.html and FloatChat-demo.webm available locally. The story works without a connection. The video is a captioned sequence of screenshots.
- The Q&A lead keeps time, signals at 2:35 and 4:05, and takes questions. Start with a one-sentence answer, add one number or example, then pause.
