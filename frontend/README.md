# EcomIQ dashboard

Run this command from the project root with the existing backend Python environment.

```powershell
python -m uvicorn frontend.app:app --host 127.0.0.1 --port 8000
```

Open [the dashboard](http://127.0.0.1:8000/dashboard/). This entry point mounts the interface alongside the project's FastAPI routes and Swagger documentation. The interface uses browser-native JavaScript, HTML, and CSS and needs no Node installation.

To run the frontend separately, use the following command from the project root.

```powershell
python -m http.server 5173 --bind 127.0.0.1 --directory frontend/static
```

Open [the standalone frontend](http://localhost:5173/). It connects to the API at `http://localhost:8000` when available. The status control shows whether the API or the saved project data is in use.

## Designs

The default dashboard opens Studio. Use **Classic** in the toolbar to open the preserved black dashboard. Its footer links back to Studio at the same route.

Both editions are also portable HTML files in the static directory. Each file includes its scripts, styles, images and compressed historical datasets. Open either file directly in a modern browser to work from the saved data. Serve them from the project to use the API.

- `classic.html` preserves the original interface.
- `studio.html` includes the titanium artwork, monthly chart explorer and animated dot mesh. Pause motion from the rail on desktop or the wave button in the mobile toolbar. A reduced-motion preference starts the mesh paused.

Run `python frontend/pack_dashboard.py` after editing Studio or rebuilding the saved data to refresh the portable Studio file.

## Data

Historical profiles cover December 2009 through May 2011. Evaluation covers June through December 2011. The overview initially shows historical customers so its figures match the API. Average order value uses the backend's mean of customer-level averages. Cancellation rate measures cancelled transaction lines among lines with a recorded customer ID.

Monthly trends, cohort filters, directory lists, and basket details come from the processed project data. Recommendations, customer lookups, benchmark results, catalog search, and bestsellers use the backend when connected. The saved datasets also support offline exploration and preserve actual model outputs.

To refresh the saved data after rerunning the pipeline, run `python frontend/build_snapshot.py` from the project root with pandas and DuckDB installed, then refresh the dashboard.

