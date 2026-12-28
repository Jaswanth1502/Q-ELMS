# Implementation plan and risks

Stages 1 to 12 follow the order in the project brief. Each stage ends with passing tests, an entry in
`IMPLEMENTATION_PROGRESS.md` and a commit.

| Risk | Effect | Mitigation |
|---|---|---|
| Statevector memory and time double per qubit | Full districts cannot be encoded | Qubit limit (default 14, server ceiling 20) and spatial decomposition |
| Penalty terms dominate the QAOA energy landscape | Few feasible samples | Smallest penalty with a proof of exactness, CVaR objective, constraint reduction before encoding, random-sampling comparison recorded |
| Decomposition loses global information | Hybrid result worse than CP-SAT | Boundary refinement rounds; gap always reported |
| Full validity after reconstruction | A plausible but invalid plan | Independent validator on the original problem; failure is stored as infeasible |
| Long solver runs block the API | Timeouts | Separate worker, heartbeat, cancellation, stale-run recovery |
| Visual references not supplied yet | Layout may differ from the mockup | Tokens and layout are centralised in one CSS file and shared components |
| Map tiles need internet access | Blank base map offline | Boundary, zones and stations are drawn from the database and work without tiles |
