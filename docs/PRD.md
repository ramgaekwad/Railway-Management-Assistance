# Railway Management Assistance | Product requirements

Draft 1 · 25 December 2026 · [Delivery plan](IMPLEMENTATION_PLAN.md)

## Product decision

Build one workspace for running a railway simulation, managing simulated traffic and reviewing dispatch recommendations. The user selected all three capabilities. Layout, performance targets and release order below are proposals to validate during implementation.

The first release targets a desktop browser and the existing local FastAPI service. All movement and commands refer to simulated trains. Real railway control, certification, automatic execution of recommendations and live operational data integration are outside this release. Existing fixtures are synthetic.

## What a successful session looks like

1. An operator opens the network, confirms the simulation clock and connection, then finds a train from the diagram or roster.
2. The operator changes the scenario, observes occupancy and inspects a conflict without losing the selected train.
3. A dispatcher compares proposed actions and delay impacts. They can reject the proposal or explicitly approve a valid one. A changed scenario requires a fresh proposal.
4. An analyst opens that run in replay, inspects events alongside the time–distance chart and returns to the current simulation without changing it.

These are workflows within the same application. They do not imply separate accounts or access roles.

## Requirements and acceptance

| ID | User need | Observable acceptance condition |
| --- | --- | --- |
| R1 | Trust the displayed state | Startup failure offers retry. Connection loss identifies stale data. Recovery reconciles infrastructure and live state without reloading the page. |
| R2 | Navigate the console | Network, trains, dispatch, infrastructure and replay are reachable from a common shell. Clock, run context and connection remain visible. Selection survives view changes while the train exists. |
| R3 | Read the network | Fit, pan and zoom retain alignment between tracks, signals, blocks and trains. Selecting a train from the diagram or keyboard-accessible list opens the same details. Direction and occupancy have cues beyond color. |
| R4 | Run a scenario | Add, start, stop, adjust speed and delete a train. Pause, resume, change weather and time scale. Confirm emergency stop and reset. Failed commands explain what happened. Reset clears obsolete selections and proposals. |
| R5 | Resolve a conflict | Show affected trains, proposed changes, method, feasibility and weighted delay with units. Support cancellation, rejection and explicit approval. Failed or stale approval leaves the simulation unchanged. |
| R6 | Edit infrastructure | Show speed limits and block state. Validate edits, surface server refusals and refresh accepted changes. Benchmarks run only on request. |
| R7 | Investigate a run | Identify the historical run and time cursor. Load history progressively, preserve event order and avoid duplicates. Switching runs cancels obsolete work. Historical controls cannot issue live commands. |
| R8 | Operate at scale | Record browser responsiveness, network activity and memory with 10, 25, 50 and 100 simulated trains. Verify two viewers converge after commands and reconnects. |

## Phase 4 scheduling rules

- A train starts stopped. The operator selects Start train or Start all to enable movement. The simulator waits for the planned departure, dispatch holds and track availability.
- A journey can include one optional via station. The pathfinder supplies intermediate stops and rejects disconnected routes and revisits. One dwell duration applies to all intermediate stops.
- The departure offset is calculated from the simulation clock at save time. Editing a journey replaces the planned times. Check the offset before saving an edit because the form initially proposes zero minutes.
- Assigning an origin platform occupies it immediately. The simulator releases it at departure or deletion. Intermediate platforms are allocated automatically. Closing an occupied platform is refused.
- Journey edits are available only while stopped before the first departure. The inspector distinguishes planned and recorded times. Previewing a schedule does not check all network conflicts or grant dispatch approval.

## Phase 5 dispatch rules

- Compare all four methods on a shared snapshot. Operators choose which method to stage. Ranking highlights the lowest feasible priority-weighted delay, including ties. Show the method actually executed when fallback occurs.
- Each projected delay is the recorded delay plus the proposed hold and extra detour time. This estimate belongs to the dispatch simulation. XGBoost and baseline accuracy are evaluated separately on later recorded simulation runs.
- An operator must explicitly confirm an approval. Applying a plan replaces existing holds, including clearing zero-valued holds. Stale, expired, incomplete and infeasible plans cannot be applied. A rejected or approved proposal can be reopened for inspection.
- Historical evaluation needs at least two chronologically separate runs, two training observations and one evaluation observation with matched prediction snapshots and arrival outcomes. Missing observations must never be presented as zero model error.

## Interaction priorities

Give the network most of the available area. Keep global simulation controls separate from train actions. A single inspector owns selected-train controls. Keep critical conflicts visible when side panels collapse. Use text and icons for state, visible keyboard focus, labeled controls, readable units and reduced-motion support. Test desktop at 1440×900 and laptop at 1280×720. At 390×844 prioritize monitoring, navigation and access to controls without page-wide horizontal scrolling.

## Proposed release measures

- Show startup failure within 12 seconds on an unavailable local API. A recovered service should work on the next retry.
- On the documented reference machine, target p95 selection-to-detail paint below 200 ms at 100 trains. Exclude server round trips and measure at least 30 selections.
- During a 30-minute two-viewer exercise, record lost connections, failed commands, divergence and memory trend. Investigate any persistent divergence or unbounded growth before release.
- Keep backend regressions green and add frontend tests for failure recovery, selection, dispatch and replay. Record real measurements separately from targets.

## Decisions still open

Light is the initial theme. A user-selected dark theme persists locally. The Network view supports an independently scrollable diagram and a fit-to-width overview. The initial SVG prototype uses one coordinate system for drawing and interaction. Validate its performance with the planned fleet sizes. Confirm the intended deployment host before changing CORS or packaging. Any future use of real data needs a separate source, permission and validation plan.
