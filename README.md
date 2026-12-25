# Alg Trainer

An offline Windows trainer for Square-1, 2×2 through 5×5, Pyraminx, Skewb, Megaminx, and FTO. Choose cases, apply the displayed scramble to your puzzle, and time your solve.

## Install on Windows

1. Download `alg-trainer-windows.zip` from the [latest release](../../releases/latest) and extract it.
2. Install Python 3.11 or later and run `install.bat` once to install the Python dependencies.
3. Open `logs\desktop\AlgTrain.Window.exe` for the standalone window, or run `start.bat` to open the trainer in your default browser. Select **EN** in the top bar for the English UI.

The standalone window requires the .NET 8 Desktop Runtime and Microsoft WebView2 Runtime. It opens maximized with the taskbar visible. Closing it stops the local server.

## Cube disciplines

The **Event** menu comes before the algset menu. For cubes, choose your U and F colors above the case list. F2L drills one pair at a time in the selected FR, FL, BR, or BL slot.

- **3×3:** 57 OLL, 21 PLL, and 41 F2L cases from SpeedCubeDB. ZBLL (472) and ZBLS (302) use SpeedCube Quest.
- **4×4:** OLL parity, PLL parity, and PLL + Parity come from the corresponding SpeedCubeDB catalogs. OLL + Parity combines the published pure parity algorithm with the OLL set. L2E, L4E, L2C, and Half Centers are generated exercise sets checked for the requested edge or center configuration.
- **5×5:** 18 published L2C and 13 published L2E cases. The **Edges** algset contains L2E, L3E, and L4E groups. L3E and L4E each have 12 generated exercises checked for exactly three or four unpaired edges.
- **2×2:** Ortega, CLL, EG-1, EG-2, LEG-1, TCLL+, TCLL−, FH, TEG-1, TEG-2, and LS.
- **Pyraminx:** LL, L3E, and L4E. **Skewb:** CLL + U, L4C, L5C, and L2L. **Megaminx:** 2-Look OLL & PLL, OLL, and PLL.

The 3×3 OLL and 4×4 OLL + Parity case lists are grouped by edge pattern in the order Dot, L-shape, Line, and Cross. OLL + Parity uses the pattern after the parity fix. Half Centers drills start with three center bars and three Yau cross edges already solved.

To rebuild the cube catalog from the saved HTML:

```powershell
.\.venv\Scripts\python.exe cube_import.py cube-source-cache
```

## Face-Turning Octahedron

FTO includes 19 generated L2C center layouts, 95 LBT cases, and 179, 44, and 17 entries for 1-, 2-, and 3-Look L3T. The multi-look sets keep the PF, TCP, TL, and LT groups from the source. Some TCP names represent the same starting position with alternative solutions.

The FTO catalogs use only outer face turns in the displayed setups and solutions. Regrips, wide turns, and slices in source algorithms are converted during import. PF and TL finish at the next stage. Other drills include a complete solution for the training position. The diagrams use the cubing.js 0.66.1 FTO net (MPL-2.0).

Sources include [Wegner's LBT table](https://zwegner.github.io/cubing/fto/lbt-algs.html), [Cubemuch's LBT catalog](https://cubemuch.com/en/algs/fto/lbt/), and the HCubist [1-Look](https://hcubist.com/learn/algorithms/fto-1l3t/), [2-Look](https://hcubist.com/learn/algorithms/fto-2-look-l3t/), and [3-Look](https://hcubist.com/learn/algorithms/fto-3-look-l3t/) tables.

## Run from source

Run `install.bat` from the project folder to create the Python environment, then run `start.bat` to open the browser version.

To add a desktop shortcut, run this from the project folder in PowerShell:

```powershell
.\.venv\Scripts\python.exe create_shortcut.py
```

To build the standalone window from source, install the .NET 8 SDK and run the first command below. The second command also works with the Windows ZIP and creates a desktop shortcut you can pin to the taskbar.

```powershell
dotnet publish desktop -c Release -o logs/desktop
.\.venv\Scripts\python.exe create_shortcut.py --app-window
```

The trainer runs offline after installation and listens only on `127.0.0.1`. In browser mode, use **✕** in the trainer's top bar to shut down the server.

## OBL trainer

Run `start.bat` and choose **Cubeshape**, **OBL**, **CO**, **EO**, **CP**, **EP**, or **PBL** from the drop-down at the top left. Each section keeps its own sessions, history, and settings. `start-obl.bat` opens the OBL section directly.

All 185 cases listed by [SQ1 OBL](https://sq1obl.com/learn/cases) use the site's **Best Alg**. The catalog also preserves the published alternatives. The 186th pattern is already oriented, available as **OBL Skip**. The diagrams track each piece's color, starting from black U and white D. For each case the setup is built by reversing the published algorithm from an oriented cube state.

To rebuild from the saved index and case pages, run from this folder:

```powershell
.\.venv\Scripts\python.exe obl_import.py obl-source-cache/index.html obl-source-cache
```

## PBL

The [HCubist PBL catalog](https://hcubist.com/learn/algorithms/square1-pbl/) contains 967 non-parity cases grouped by top-layer permutation. The trainer shows both layers with side colors and the equator state. Each listed solution brings the displayed scramble to the fully solved position.

## CO, EO, CP and EP

The [SpeedCubeDB Square-1 sets](https://speedcubedb.com/a/SQ1) provide 7 CO, 7 EO, 8 CP, and 49 EP cases. The trainer uses the first published algorithm that solves the published setup for that stage. Groups use the training algorithm's slice count. Orientation stages show black and white stickers. Permutation stages also show the four lateral sticker colors.

```powershell
.\.venv\Scripts\python.exe stage_import.py stage-source-cache
```

## How to train

- Pick individual **cases** or entire **slice-count** groups on the left.
- Hold **Space** until the timer turns green, then release to start. Press any regular key to stop and save the solve. Press **Esc** to discard the attempt.
- The checkbox to the left of the **Alg** panel shows or hides the algorithm. The trainer remembers that setting between scrambles.
- **Final U/D** adds a random turn to both layers at the end of the next scramble. The resulting position still allows an immediate slice `/`. The displayed alg starts with the inverse U/D so you can follow the source alg from its intended orientation.

| Mode | What it drills |
| --- | --- |
| **Shuffle bag** | Every selected case once per cycle, in a shuffled order. Skipping a case puts it back in the bag. |
| **Weak cases** | Tilts the odds toward cases that are new or need more reps. Solve times are compared within the same slice count. |
| **Random** | Picks independently from the selected cases. The same case can come up twice in a row with different setups. |

Sessions keep separate solve histories. **Stats** includes best and mean times, Ao5/Ao12, rolling means (Mo5/Mo12), and a breakdown by case and slice count.

## Case database

Cases are grouped by the minimum number of slices required to reach cubeshape, computed with breadth-first search over the ordered top and bottom layer shapes. The included dataset covers **169 cases**. The solved shape is excluded from training.

The embedded source catalog preserves all **170 cards and 173 nonempty published algs** from the downloaded page, including alternatives and failures. The report shows 164 algs that solve the listed setup, 2 that work after a U/D adjustment, and 7 that never reach cubeshape from any tested orientation of their listed setups. Those seven cases use the inverse of the published setup as the training alg. The database records the origin of each training alg separately from the source catalog.

To refresh the dataset, use PowerShell from the project folder:

```powershell
.\.venv\Scripts\python.exe parser.py
.\.venv\Scripts\python.exe parser.py --html "path\to\SQ1CS.html"
```

Use the second command if you saved the full SpeedCubeDB page locally. Restart the trainer after an import. The import report is in [data/algorithms.json](data/algorithms.json).

## Local data and backups

The app creates its own settings, sessions, history, and logs at runtime. To back up your setup, stop the server and copy the `data` folder somewhere safe. The repository includes only the case dataset and the computed shape distances.

## Development

The app uses Flask, plain JavaScript, and SVG. The example rebuild commands above assume you have saved the corresponding source HTML pages locally. The published catalogs are ready to use after installation. Python tests cover move legality, algorithm verification, scramble generation, session history, and the API.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The optional browser smoke test uses Node.js with Playwright and Chromium. Install Playwright in a development environment, then run `node tests/browser.mjs`. Set `SQ1_TEST_CHROMIUM` or `SQ1_TEST_PYTHON` if you use nondefault executable paths.
