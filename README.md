# VeritasScreen

Campus resume screening with contact redaction, rule-based eligibility and explainable ranking, plus a built-in Scrum workspace.

## Run it on Windows

1. Install Python 3.12 or newer and Node.js 20 or newer.
2. Double-click `start.bat`. The first run downloads everything it needs.
3. If you have no admin login, double-click `create-admin.bat`. The password needs at least 12 characters.

The site opens at http://localhost:5173.

On macOS or Linux, run `pip install -r requirements.txt && python app.py` in `backend`, and `npm install && npm run dev` in `frontend`.

## Display

The 3D background (`frontend/src/scene/resumeScene.js`) runs at full frame rate and is meant for a computer with a dedicated GPU. The pause button beside the theme switch stops it. If it stutters on a laptop with two GPUs, open Windows Settings, System, Display, Graphics, and set your browser to High performance.

## Agile workspace

Admins and faculty open it from the sidebar.

| Scrum element | Where it lives |
| --- | --- |
| Product backlog | Drag to order, MoSCoW priority, epics, acceptance criteria, story points |
| Sprint planning | Plan a sprint, pull items in, compare with recent velocity, start it |
| Sprint backlog and board | To do, In progress, In review, Done |
| Daily scrum | One note per member per day, with blockers |
| Sprint review data | Burndown, and velocity of committed against completed points |
| Retrospective | Went well, improve, actions. An action can become a backlog item |

Rules the API enforces:

- One sprint runs at a time.
- Every item needs an estimate before its sprint starts.
- Points and status lock when a sprint completes. Unfinished items return to the backlog or move to a planned sprint.

Companies also get a hiring board on each job: drag a candidate between stages.

## Demo mode

`start-demo.bat` opens the app at http://localhost:5174 with invented students, companies and sprints. Sign in with the buttons on the sign-in page. It has its own database, rebuilt at each start, so your real data is never touched and changes are not kept.

`record-demo.bat` films a two-minute tour of that sample data and saves `demo-video.mp4`.

## Sample data in the main app

`add-samples.bat` adds 18 invented students, 3 companies and 5 jobs with applications to the main app. It backs up the database first and adds no sprints. `remove-samples.bat` takes them out again. Sample accounts use `.example` email addresses.

## Tests

`python -m unittest discover -s tests` from `backend`.
