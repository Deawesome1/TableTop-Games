# BestMove v0.6 — Design research and product hypotheses

## Research translated into the game

- Tuch et al. (2012), The role of visual complexity and prototypicality regarding first impression of websites: https://research.google/pubs/the-role-of-visual-complexity-and-prototypicality-regarding-first-impression-of-websites-working-towards-understanding-aesthetic-judgments/ — visual impressions form rapidly; balance distinctive atmosphere with clear conventional controls. Implementation: chess-club title screen, one dominant daily action, conventional settings and navigation.
- Ryan, Rigby & Przybylski (2006), The Motivational Pull of Video Games, doi:10.1007/s11031-006-9051-8 — competence, autonomy and relatedness predict enjoyment and future play. Implementation: qualitative feedback, optional coach, selectable appearance, hints, untimed practice and real community choices.
- Nielsen Norman Group, Progressive Disclosure, https://www.nngroup.com/articles/progressive-disclosure/ — secondary features should not impede primary tasks. Implementation: settings dialog, dedicated game and appearance tabs, review details only on demand.
- Wardle GDC 2022 interview/report, https://www.gamedeveloper.com/marketing/josh-wardle-reflects-on-the-the-unconventional-road-to-wordle-s-success — shared daily puzzle and spoiler-free shareability inspired daily challenge, daily completion marks and existing result sharing.
- Silverman & Barasch (2023), On or Off Track, doi:10.1093/jcr/ucac029 — tracked streaks can influence subsequent participation, but broken streaks can discourage it. Implementation: informational streak and completion, no guilt language or forced attendance.
- web.dev, Core Web Vitals, https://web.dev/articles/defining-core-web-vitals-thresholds — responsive interaction and layout stability matter. Implementation: persistent square elements, image reuse, measured artwork preloading before clock starts, fixed grid geometry.
- W3C, WCAG 2.3.3, https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions — avoid unnecessary motion; honor reduced-motion preferences. Implementation: optional decorative ambient light only, no gameplay scaling or animation, sound off by default.

## Validation plan

The research supports design hypotheses, not guaranteed conversion improvements. Compare first-play conversion, daily completion, day-one/day-seven return, share usage, and player-reported ease of control using consented aggregate measurement or manual pilot observation. Do not add third-party tracking by default. Target LCP <= 2.5s, INP <= 200ms, CLS <= 0.1 at the 75th percentile; verify actual conditions with mobile field data. Run desktop, portrait and landscape interaction checks. No claims of improved retention until measured.

## Asset policy

The title-screen scenery is CSS layout/geometry, not generated image files. All game piece artwork is the existing human-made licensed upstream SVG collection. No new fonts, image assets, ads, fake user counts or external analytics. Optional original synthesized UI tones are not music or third-party recordings.
