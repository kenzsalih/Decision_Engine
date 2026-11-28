User CLI Input  (main)          Web demo (web/, optional)
     ↓                                  ↓
CLI Interface                    Browser form → web/bridge.py (Pyodide)
     ↓                                  ↓
            JSON Decision Model (same structure)
              ↑                          ↑
              └── JSON files: saved/loaded by both the CLI (mode 3 + save prompt)
                  and the web demo (Export / Import), so they are interchangeable
                         ↓
         Decision Engine Pipeline (run_engine)
                         ↓
           Ranked Output + Explanation
