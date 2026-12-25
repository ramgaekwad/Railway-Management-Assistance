# Implementation plan

[Product requirements](PRD.md) · [Setup and test commands](../README.md)

## Current state

Phase 1 browser checks are partially complete. The Phase 2 workspace now supports light and dark themes. The Phase 3 schematic derives a corridor and branches from the network. Phase 4 train creation, journey editing, platform management and timetable inspection are implemented. Phase 5 dispatch review is implemented. Phase 6 focuses on progressive replay and analytics. Work from the repository root. Application paths below are relative to `railway_traffic_control/`. Update this page after each slice with changed behavior, verification evidence and the next open item. Keep the product requirements focused on outcomes.

The initial review found 40 passing backend tests and a successful production build. No browser load baseline was established. The original frontend had a single React root, a fixed 1400×800 canvas, duplicated train actions and a combined replay/infrastructure component. FastAPI publishes status roughly every 500 ms. SQLite stores run context and event history.

## Delivery sequence

| Phase | Scope and primary files | Exit check |
| --- | --- | --- |
| 1. Reliable state (R1, R6) | Centralize service addresses, reconcile HTTP and WebSocket updates, expose retry and make benchmarks explicit. Start in `frontend/src/App.tsx`, `services/api.ts` and `components/OperationsInsights.tsx`. | Cold start, offline retry, delayed response, reconnect and reset pass. Opening infrastructure submits zero jobs. |
| 2. Console shell (R2) | Extract navigation, status header and inspector. Consolidate tokens in `App.css`. Move view state out of the stream lifecycle. | Verify the three PRD viewports, keyboard navigation, stale status and persistent selection. |
| 3. Network diagram (R3) | In `TrackVisualization.tsx`, share geometry between drawing and hit testing. Separate static tracks from dynamic markers. Add fit, pan, zoom and selection. | Check both directions, stations, overlapping labels, resize and pointer alignment at multiple zoom levels. Measure SVG redraw cost and compare with the original Canvas version. |
| 4. Scenario controls (R4, R6) | Consolidate `TrainList`, `ControlPanel` and `AddTrainModal` actions. Separate infrastructure edits from analytics. | Exercise the full train lifecycle, invalid input, occupied block refusal, reset and emergency confirmation. |
| 5. Dispatch (R5) | Extract proposal review and job polling. Display method, per-train differences and stale or infeasible outcomes. Preserve backend validation in `backend/main.py` and `backend/models/dispatch.py`. | Test cancel, reject, approve once, duplicate approval, scenario changes and rollback. |
| 6. Replay and analysis (R7) | Split replay from `OperationsInsights`. Render the first page promptly, follow cursors and isolate historical state from live updates. | Verify 0, 500, 501 and 2,501 events, switching runs mid-load and returning to live mode. |
| 7. Release verification (R8) | Profile the PRD workloads, run accessibility checks and verify launcher and Docker serving paths. Document supported environments. | Publish measured results, outstanding limitations and reproducible startup steps. |

## Phase 1 work queue

- [x] P1.1 Configure one HTTP origin and derive the WebSocket address. Retain the existing local default.
- [x] P1.2 Bound startup requests, provide retry, suppress duplicate initial loads and protect live updates from stale responses.
- [x] P1.3 Start benchmark jobs only from the run button. Clear abandoned loading state when switching views.
- [x] P1.4 Add automated frontend regression checks and run the production build.
- [ ] P1.5 Verify in a browser with the server unavailable, restored and restarted. Check two tabs, reset, pending commands and stale indicators. Record request counts and screenshots before Phase 2.

## Browser checks and next steps

- [x] Start with FastAPI offline, verify Retry appears, then start an isolated backend. Chrome recovered automatically with one request to each of the five startup endpoints.
- [x] Select a train from the SVG, start it, observe movement and occupancy, zoom in, switch to infrastructure and replay, then verify selection on return to Trains.
- [x] Open two viewers. Confirm the running train in both, reset the disposable simulation in one and verify the other clears its selection and returns to stopped.
- [ ] Exercise connection loss during pending commands, including a stalled WebSocket and a backend restart. Complete keyboard-only workflow testing.
- [ ] Test dense train labels and profile larger fleets. Signals are spaced schematically. Check non-linear networks, parallel lines and long station names before supporting arbitrary imports.

## Phase 2 and 3 progress

- [x] Add persistent theme selection, navigation icons, compact mobile controls and reduced-motion support.
- [x] Inspect desktop, laptop and phone Network screens in Chrome at 1440×900, 1280×720 and 390×844 CSS pixels. Verify mobile Fit and independent map scrolling.
- [x] Derive station coordinates from track connections and station positions. Smooth marker movement between status updates. Provide arrow-key panning when zoomed.
- [x] Show platform length, operating state and reported train assignment. Highlight the selected train's current segment or a unique next connection.
- [ ] Profile 10–100 trains, check dense marker labels and compare rendering with baseline. Test all views on narrow screens and verify keyboard panning interactively.

## Phase 4 delivery

- [x] Preview train details, routing and simulated stop times before creating the service. Revalidate on save. The preview reserves nothing.
- [x] Support a single optional via station, common intermediate dwell, relative origin departure and an optional origin platform. Preserve automatic intermediate allocation and movement constraints.
- [x] Restrict journey edits to stopped trains before first departure. Log route changes for replay. Reject invalid routes and occupied, closed or incompatible origin platforms.
- [x] Display scheduled and actual arrival and departure times in the selected train inspector. Show a countdown before scheduled departure.
- [x] Allow opening or closing platforms in Infrastructure. Reject occupied platform closures on the server.
- [x] Exercise the wizard in Chrome, including route review, saving, editing, reverse travel preview and selection after creation.
- [ ] Follow-up checks include mobile wizard layout and concurrent edits by two viewers. No version-based edit locking is implemented.

## Phase 5 delivery

- [x] Compare FCFS, priority, custom ordering and OR-Tools CP-SAT on the same simulation snapshot. Show solver fallback, feasibility, conflict count, solve time, maximum wait and weighted delay. Preserve ties and exclude infeasible results from ranking.
- [x] Review service-level holds, reroutes, detour costs and projected delays. Open a service from the comparison or the live conflict list. Display rule-based steps separately.
- [x] Provide cancellation, rejection and two-step approval. Refresh pending proposal status every three seconds while Dispatch is visible. Recheck feasibility and material state on the server before applying a plan. Include planned times, dwell and allocated platform in the state comparison.
- [x] Reopen up to ten recent live proposals on request. Display closed decisions without action buttons.
- [x] Run historical delay evaluation on demand. Show the eligible data requirement when there is no chronological split. Model scores use synthetic simulation histories.
- [ ] Follow up with a browser exercise on a populated history and a larger fleet. The current browser database had zero eligible observations. The history menu limits rendering to ten proposals after fetching the current run's proposal list.

## Engineering constraints

Keep the existing React, TypeScript, Vite, FastAPI and SQLite stack for the first slice. Introduce libraries only for demonstrated needs. Preserve API payloads, solver semantics, run isolation and approval rollback. Keep simulation state server-owned. Never retry a mutating command automatically. Use a disposable database for interactive reset tests.

## Verification log

| Date | Scope | Evidence |
| --- | --- | --- |
| 2026-12-25 | Pre-change | Backend unittest discovery passed 40 tests. Vite build passed with 77.78 kB gzipped JS. Browser performance remains unmeasured. |
| 2026-12-25 | P1.1 through P1.4 | Three Node tests passed for local and secure addresses and snapshot merging. TypeScript and Vite production build passed with 78.12 kB gzipped JS. Browser host unavailable and Chrome minimized. P1.5 remains open. |
| 2026-12-25 | Console and diagram | Chrome desktop checks above passed using a temporary database. Five frontend tests passed. Browser access used the Windows Chrome window. |
| 2026-12-25 | Themes and schematic | Seven frontend tests passed. Production build passed. Chrome verified dark theme across reload, four New Delhi platform entries and Rajdhani Express highlighting the New Delhi–Ghaziabad segment. Viewports used a local iframe, not physical mobile devices. |
| 2026-12-25 | Phase 4 | 42 backend tests and eight frontend tests passed. TypeScript and Vite build passed. Chrome created and edited a 75 km New Delhi–Ghaziabad–Moradabad service and previewed and created the 25 km Ghaziabad–New Delhi service. Both were removed from the disposable simulation. |
| 2026-12-25 | Phase 5 | 44 backend tests, 10 frontend tests and production build passed. Chrome verified a four-method tie, insufficient history, approval confirmation and back, rejection, and read-only recovery after reload. Approval and stale checks were exercised in isolated backend tests. |
