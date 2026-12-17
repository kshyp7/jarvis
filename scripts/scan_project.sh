#!/usr/bin/env bash
# Jarvis project scanner: a cheap, read-only summary of a repo so Jarvis
# doesn't burn tokens opening files to learn the basics.
# Usage: scan_project.sh [path]
set -u
ROOT="${1:-.}"
cd "$ROOT" 2>/dev/null || { echo "Cannot open $ROOT"; exit 1; }

PRUNE='-name node_modules -o -name .git -o -name vendor -o -name dist -o -name build -o -name .next -o -name Pods -o -name .venv -o -name venv -o -name __pycache__ -o -name target -o -name .gradle -o -name DerivedData'
# show <prefix> <max> <find tests...>: print up to <max> matches, one per line, paths kept
# whole even with spaces (null-delimited, works with BSD and GNU find).
show() {
  local prefix="$1" max="$2" n=0 p; shift 2
  while IFS= read -r -d '' p; do
    printf '%s%s\n' "$prefix" "$p"
    n=$((n + 1)); [ "$n" -ge "$max" ] && break
  done < <(find . \( $PRUNE \) -prune -o "$@" -print0 2>/dev/null)
}

echo "# Jarvis scan: $(pwd)"
echo
echo "## Languages (files by extension, top 12)"
find . \( $PRUNE \) -prune -o -type f -name '*.*' -print 2>/dev/null \
  | sed 's/.*\.//' | grep -E '^[A-Za-z0-9]{1,10}$' | sort | uniq -c | sort -rn | head -12

echo
echo "## Manifests & frameworks"
for f in package.json pnpm-workspace.yaml yarn.lock pnpm-lock.yaml requirements.txt pyproject.toml Pipfile poetry.lock \
         go.mod Cargo.toml pom.xml build.gradle build.gradle.kts composer.json Gemfile mix.exs pubspec.yaml \
         Package.swift Podfile '*.xcodeproj' '*.csproj' '*.sln' CMakeLists.txt Makefile deno.json; do
  show "- " 3 -name "$f"
done
if [ -f package.json ] && command -v jq >/dev/null; then
  echo
  echo "### package.json"
  jq -r '"name: \(.name // "-")",
         "scripts: \((.scripts // {}) | keys | join(", "))",
         "deps: \(((.dependencies // {}) + (.devDependencies // {})) | keys
            | map(select(test("^(react|next|vue|nuxt|svelte|@angular/core|express|@nestjs/core|fastify|koa|electron|react-native|expo|jest|vitest|mocha|cypress|playwright|@playwright/test|prisma|typeorm|sequelize|mongoose|tailwindcss|typescript|vite|webpack)$")))
            | join(", "))"' package.json 2>/dev/null
fi
for f in requirements.txt pyproject.toml; do
  [ -f "$f" ] && { echo; echo "### $f (framework hints)"; grep -Eio 'django|flask|fastapi|celery|sqlalchemy|pytest|pandas|torch|tensorflow|scikit-learn|langchain|anthropic|openai' "$f" | sort -fu | tr '\n' ' '; echo; }
done

echo
echo "## Tests"
for d in test tests __tests__ spec e2e cypress playwright Tests UITests; do
  show "- dir: " 3 -type d -name "$d"
done
for f in 'jest.config.*' 'vitest.config.*' pytest.ini conftest.py 'playwright.config.*' 'cypress.config.*' phpunit.xml .rspec karma.conf.js; do
  show "- config: " 2 -name "$f"
done

echo
echo "## CI / infra"
[ -d .github/workflows ] && ls .github/workflows | sed 's/^/- github: /'
for f in .gitlab-ci.yml bitbucket-pipelines.yml Jenkinsfile .circleci azure-pipelines.yml fastlane Fastfile \
         Dockerfile docker-compose.yml docker-compose.yaml compose.yaml '*.tf' serverless.yml vercel.json netlify.toml \
         app.yaml Procfile k8s helm Chart.yaml .env.example; do
  show "- " 2 -name "$f"
done

echo
echo "## Claude Code setup already present"
for f in CLAUDE.md .claude/CLAUDE.md AGENTS.md .claude/jarvis-project.md; do [ -e "$f" ] && echo "- $f ($(wc -l < "$f" | tr -d ' ') lines)"; done
[ -d .claude/agents ] && ls .claude/agents | sed 's/^/- agent: /'
[ -d .claude/skills ] && ls .claude/skills | sed 's/^/- skill: /'

echo
echo "## Top-level layout"
ls -1p | head -40

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo
  echo "## Git"
  echo "- branch: $(git branch --show-current 2>/dev/null)"
  echo "- default remote HEAD: $(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || echo unknown)"
  echo "- commits: $(git rev-list --count HEAD 2>/dev/null || echo 0); last: $(git log -1 --format='%cr — %s' 2>/dev/null)"
  echo "- hotspots (most-changed files, last 300 commits):"
  git log -300 --name-only --format= 2>/dev/null | grep -v '^$' | sort | uniq -c | sort -rn | head -10 | sed 's/^/  /'
fi
