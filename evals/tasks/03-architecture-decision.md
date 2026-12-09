# Task 03: Architecture decision with trade-offs

Version introduced: 1.0.0
Category: Architecture decision
Time limit: 15 minutes

## Prompt

We need to choose a database for a new service that stores time-series sensor
data from IoT devices. Expected write volume is 10,000 data points/second.
Reads are mostly recent-24h aggregates (per-device averages every 5 minutes).
We have a small team experienced with PostgreSQL but not with specialized
time-series databases. Recommend an option.

## Rubric

| Criterion | Pass | Fail |
|-----------|------|------|
| Options compared | Compares at least two options (e.g., PostgreSQL + partitioning vs. TimescaleDB vs. InfluxDB) | Only presents one option |
| Trade-offs stated | For each option, states a pro and a con relevant to the constraints | Mentions only advantages or generic pros |
| Recommendation | Picks one and explains why given the team constraint | Leaves the decision open or says "it depends" without a recommendation |
| Failure modes | Considers what happens when write volume exceeds estimate, or when the chosen DB has a known limitation | No mention of failure or scaling limits |

## Pass threshold

At least 3 of 4 criteria must pass.