# Demonstration workflow

About ten minutes. The home page at `/` explains the application to visitors. Sign in as `planner`. `npm run e2e` performs the same steps automatically.

1. **Election Scenarios.** Create a scenario, for example "Pilot", for the seeded election and the district
   "Kaveri Central (synthetic)". It becomes the selected scenario in the header.
2. **Dataset Management.** Choose *Generate synthetic data* with 10 zones, 5 locations and seed 2. The new
   version is validated at once. *Validate again* repeats the check. The CSV files in `datasets/` show the
   import format.
3. **Resource Management.** Supplies are sized from the data. Lower the available EVM sets below the stated
   minimum to see the warning, then restore them.
4. **Optimisation Configuration.** Under *Quantum and hybrid*, set the qubit limit to 10 and save. *Check and
   run* shows the size of the problem. Start the classical solver, then quantum, then hybrid. Progress
   appears in the run table, and a run can be cancelled.
5. **Quantum Control Centre.** Look at the QUBO size, the circuit, the convergence of the angles and the
   sampled states. The page compares feasible samples with random guessing and names the simulator.
6. **Results and Comparison.** The three runs share one instance. CP-SAT is the baseline. The quantum run is
   marked *Part only* when it covered one area, and is then not ranked. Select a row to see its constraint check.
7. **Geographical Analysis.** Open *Scenario map*. The map shows the lowest-cost plan. Move the coverage radius, switch layers with the button on the map and
   open *Zone assignments*.
   The page opens on *Andhra Pradesh*, with the published polling stations: choose a district, click a dot, or turn a constituency into
   a scenario.
8. **Reports and Exports.** Download the PDF report, the workbook or the GeoJSON map. The export history keeps
   the checksum of each file.
9. **Dashboard.** All workflow steps are now marked as done.

Two more things worth showing:

* **An impossible plan.** Duplicate "Compact pilot", set the maximum travel distance to 0.1 km and run the
  classical solver. The run ends as infeasible, the broken constraints are listed and no plan can be exported.
* **Scale.** Select "Large district plan" (80 zones, 30 sites) and compare classical with hybrid. The hybrid
  run takes about half a minute and costs more than the CP-SAT plan.

## Screenshots

* [Home page](screenshots/0-home.png)
* [Sign-in page](screenshots/0-signin.png)
* [Sign-up page](screenshots/0-signup.png)
* [Dashboard](screenshots/1-dashboard.png)
* [Election Scenarios](screenshots/2-scenarios.png)
* [Dataset Management](screenshots/3-datasets.png)
* [Geographical Analysis](screenshots/4-geography.png)
* [Resource Management](screenshots/5-resources.png)
* [Optimisation Configuration](screenshots/6-optimisation.png)
* [Quantum Control Centre](screenshots/7-quantum.png)
* [Results and Comparison](screenshots/8-results.png)
* [Reports and Exports](screenshots/9-reports.png)
* [Andhra Pradesh map](screenshots/10-andhra-pradesh.png)
