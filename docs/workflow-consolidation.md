# Workflow consolidation — apply after granting Workflows permission

GitHub App lacks Workflows permission, so this PR cannot modify .github/workflows/*. Apply manually or grant permission, then:

1. Replace .github/workflows/daily-football-summary.yml with:

```yaml
name: Daily Football Summary

# Single daily workflow (consolidated; the second competing workflow was
# removed). Data: football-data.org free tier — requires Actions secret
# FOOTBALL_DATA_API_KEY. Without it the generator logs a clear warning and
# exits 0 (no failure-email spam).
on:
  schedule:
    - cron: "0 3 * * *"      # 03:00 UTC — primary
    - cron: "30 3 * * *"     # retry, no-op if primary published
    - cron: "0 4 * * *"      # last chance, no-op if published
  workflow_dispatch:
    inputs:
      backfill_days:
        description: "Number of past days to backfill (0 = today only)"
        type: string
        default: "0"

permissions:
  contents: write
  pages: write

concurrency:
  group: daily-football-summary
  cancel-in-progress: false

jobs:
  summary:
    runs-on: ubuntu-24.04
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 1
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Verify imports
        run: python -c "import sys; sys.path.insert(0, 'football'); import football_data, report, generate_summary; print('ok')"
      - name: Unit tests
        run: python -m unittest football.tests -v
      - name: Generate football summary
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
          FOOTBALL_DATA_API_KEY: ${{ secrets.FOOTBALL_DATA_API_KEY }}
        run: |
          ARGS="--out summaries --repo ${{ github.repository }} --branch main --push"
          if [ "${{ github.event_name }}" = "schedule" ]; then
            ARGS="$ARGS --skip-if-exists"
          fi
          if [ "${{ github.event_name }}" = "workflow_dispatch" ] \
             && [ "${{ inputs.backfill_days }}" != "0" ]; then
            ARGS="$ARGS --backfill ${{ inputs.backfill_days }}"
          fi
          echo "Running: python football/generate_summary.py $ARGS"
          python football/generate_summary.py $ARGS
```

2. Delete .github/workflows/daily-football.yml (second competing workflow).
