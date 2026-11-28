Input JSON
    ↓
Validator Layer          (engine/validator.py)
    ↓
Input Parser             (engine/input_parser.py → dataclasses)
    ↓
Constraint Filter        (engine/constraint_filter.py)
    ↓
Normalization            (engine/normalization.py)
    ↓
Scoring                  (engine/scoring.py → UtilityBreakdown per criterion)
    ↓
Ranking                  (engine/ranking.py)
    ↓
Final Ranked Output + Explanation table (cli_interface.py)

Note: there is no separate explanation module. The explanation is the
UtilityBreakdown produced during scoring (raw value, utility, weight and
contribution for every criterion), which the CLI prints for each option.
