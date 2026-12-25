"""Render the public GitHub contribution calendar. No third-party chart service."""
from datetime import date
import json
from pathlib import Path
import subprocess

query = """query {
  user(login: "iamthelaughingsun") {
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER) { totalCount }
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
  }
}"""
user = json.loads(subprocess.check_output(['gh', 'api', 'graphql', '-f', 'query=' + query]))['data']['user']
calendar = user['contributionsCollection']['contributionCalendar']
days = [day for week in calendar['weeks'] for day in week['contributionDays']]
active = sum(day['contributionCount'] > 0 for day in days)
svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 206" width="960" height="206">',
       '<rect width="960" height="206" rx="16" fill="#070708"/>',
       '<g font-family="monospace" font-size="16" fill="#adff28">']
metrics = [f"{calendar['totalContributions']} contributions", f"{active} active days",
           f"{user['repositories']['totalCount']} public repos", days[-1]['date']]
for x, label in zip([30, 310, 547, 820], metrics):
    svg.append(f'<text x="{x}" y="36">{label}</text>')
for col, week in enumerate(calendar['weeks']):
    for day in week['contributionDays']:
        row = date.fromisoformat(day['date']).isoweekday() % 7
        level = sum(day['contributionCount'] >= n for n in (1, 4, 9, 18))
        color = ['#19191c', '#51202b', '#a32140', '#ff1749', '#adff28'][level]
        svg.append(f'<rect x="{30+17*col}" y="{61+17*row}" width="14" height="14" rx="3" fill="{color}"/>')
Path('activity.svg').write_text('\n'.join(svg + ['</g></svg>\n']))
print(metrics)
