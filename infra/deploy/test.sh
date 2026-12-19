#!/usr/bin/env bash
# Tests for deploy.sh and bootstrap.sh with a stand-in `docker`. No server needed.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
fails=0
check() { local what="$1"; shift; if "$@" >/dev/null 2>&1; then echo "ok   $what"; else echo "FAIL $what"; fails=$((fails + 1)); fi; }

sha="0123456789abcdef0123456789abcdef01234567"
old="89abcdef0123456789abcdef0123456789abcdef"
prefix="ghcr.io/owner"

# A copy of infra/ to work in, with a stand-in docker that logs what it is asked and answers health.
mkdir -p "$work/infra/deploy" "$work/bin"
cp "$here/deploy.sh" "$work/infra/deploy/"
printf 'DOMAIN=app.example.com\nBACKEND_IMAGE=%s/factory-backend:%s\nPOSTGRES_PASSWORD=a$b&c=d\n' "$prefix" "$old" >"$work/infra/.env"
cat >"$work/bin/docker" <<STUB
#!/usr/bin/env bash
echo "docker \$*" >>"$work/calls"
if [ "\$1 \$2" = "compose ps" ] && [ "\$3" = "--format" ]; then
  for svc in api web worker beat caddy db redis; do
    state=running; [ "\$svc" = "\${STUB_DOWN:-}" ] && state=restarting
    # Like Docker: healthy where there is a health check, a trailing space where there is none.
    case "\$svc" in api|worker) echo "\$svc \$state healthy" ;; *) echo "\$svc \$state " ;; esac
  done
fi
[ "\$1 \$2" = "compose pull" ] && [ -n "\${STUB_PULL_FAIL:-}" ] && { echo "pull access denied" >&2; exit 1; }
[ "\$1 \$2" = "compose up" ] && [ -n "\${STUB_UP_FAIL:-}" ] && { echo "service migrate didn't complete successfully" >&2; exit 1; }
if [ "\$1" = "images" ]; then
  printf '%s\\n' "$sha" "$old" "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
fi
if [ "\$1 \$2" = "compose exec" ]; then
  [ -n "\${STUB_HEALTH_FAIL:-}" ] && exit 1
  echo '{"status":"ok","sha":"'\${STUB_SHA:-0123456}'","database":"ok"}'
fi
STUB
chmod +x "$work/bin/docker"
export PATH="$work/bin:$PATH" DEPLOY_HEALTH_TIMEOUT=5
sleep() { :; }   # the loop waits in 5-second steps; do not
export -f sleep
deploy() { (cd "$work/infra" && ./deploy/deploy.sh "$@"); }

check "a short or odd sha is refused" bash -c "! '$here/deploy.sh' abc $prefix"
check "an upper-case prefix is refused" bash -c "! '$here/deploy.sh' $sha 'GHCR.io/Owner'"

deploy "$sha" "$prefix" >"$work/out" 2>&1
check "a good deploy succeeds" test "$?" -eq 0
check "backend image points at the sha" grep -qx "BACKEND_IMAGE=$prefix/factory-backend:$sha" "$work/infra/.env"
check "web image points at the sha" grep -qx "WEB_IMAGE=$prefix/factory-web:$sha" "$work/infra/.env"
check "GIT_SHA is the short sha" grep -qx "GIT_SHA=0123456" "$work/infra/.env"
check "other .env lines are untouched, special characters included" grep -qxF 'POSTGRES_PASSWORD=a$b&c=d' "$work/infra/.env"
check "DOMAIN is kept" grep -qx "DOMAIN=app.example.com" "$work/infra/.env"
check "pull comes before up" bash -c "grep -n 'compose pull' '$work/calls' | head -1 | cut -d: -f1 | xargs -I{} test {} -lt \$(grep -n 'compose up' '$work/calls' | head -1 | cut -d: -f1)"
check "history records the deploy" grep -q "$sha" "$work/infra/.deploy-history"

# A health answer for another commit is a failed deploy, and says how to go back.
(cd "$work/infra" && STUB_SHA=ffffff ./deploy/deploy.sh "$old" "$prefix") >"$work/out" 2>&1
status=$?
check "a wrong commit in /api/health fails the deploy" test "$status" -ne 0
check "and names the way back" grep -q "to run it: ./deploy/deploy.sh $sha" "$work/out"

STUB_HEALTH_FAIL=1 deploy "$sha" "$prefix" >"$work/out" 2>&1
status=$?
check "an app that never answers fails the deploy" test "$status" -ne 0

# Pull or up failing (a failed migration) also puts the old names back.
for failing in STUB_PULL_FAIL STUB_UP_FAIL; do
  printf 'BACKEND_IMAGE=%s/factory-backend:%s\nWEB_IMAGE=%s/factory-web:%s\nGIT_SHA=89abcde\n' "$prefix" "$old" "$prefix" "$old" >"$work/infra/.env"
  env "$failing=1" bash -c "cd '$work/infra' && ./deploy/deploy.sh $sha $prefix" >"$work/out" 2>&1
  status=$?
  check "$failing fails the deploy" test "$status" -ne 0
  check "$failing: the previous images are named again" grep -qx "BACKEND_IMAGE=$prefix/factory-backend:$old" "$work/infra/.env"
  check "$failing: the way back is printed" grep -q "to run it: ./deploy/deploy.sh $old" "$work/out"
done

# A failed deploy puts the previous image names back in .env.
printf 'BACKEND_IMAGE=%s/factory-backend:%s\nWEB_IMAGE=%s/factory-web:%s\nGIT_SHA=89abcde\n' "$prefix" "$old" "$prefix" "$old" >"$work/infra/.env"
STUB_HEALTH_FAIL=1 deploy "$sha" "$prefix" >"$work/out" 2>&1
check "a failed deploy restores the previous backend image" grep -qx "BACKEND_IMAGE=$prefix/factory-backend:$old" "$work/infra/.env"
check "and the previous web image" grep -qx "WEB_IMAGE=$prefix/factory-web:$old" "$work/infra/.env"
check "and the previous GIT_SHA" grep -qx "GIT_SHA=89abcde" "$work/infra/.env"
check "and says how to run it" grep -q "deploy.sh $old" "$work/out"

# First deploy: .env still holds the dev names from .env.example, which are no earlier release.
printf 'BACKEND_IMAGE=factory-backend:local\nWEB_IMAGE=factory-web:local\nGIT_SHA=local\n' >"$work/infra/.env"
STUB_HEALTH_FAIL=1 deploy "$sha" "$prefix" >"$work/out" 2>&1
check "a failed first deploy says there is no earlier version" grep -q "first deploy" "$work/out"
check "and does not print a way back to 'local'" bash -c "! grep -q 'to run it' '$work/out'"
check "and does not write the dev names back" bash -c "! grep -q ':local' '$work/infra/.env'"

# The web service down means the deploy failed, even though the api answers.
STUB_DOWN=web deploy "$sha" "$prefix" >"$work/out" 2>&1
status=$?
check "a web service that is not running fails the deploy" test "$status" -ne 0

# After a good deploy old images are pruned.
printf 'BACKEND_IMAGE=%s/factory-backend:%s\nWEB_IMAGE=%s/factory-web:%s\nGIT_SHA=89abcde\n' "$prefix" "$old" "$prefix" "$old" >"$work/infra/.env"
: >"$work/calls"
deploy "$sha" "$prefix" >/dev/null 2>&1
check "an older release's images are removed" grep -q "rmi $prefix/factory-backend:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" "$work/calls"
check "the new and the previous release are kept" bash -c "! grep -q 'rmi .*:$sha\\|rmi .*:$old' '$work/calls'"
check "nothing but the app's images is touched" bash -c "! grep -q 'prune' '$work/calls'"

# bootstrap.sh: arguments and a dry run (it changes nothing).
check "bootstrap needs a public key" bash -c "! BOOTSTRAP_DRY_RUN=1 '$here/bootstrap.sh'"
check "bootstrap refuses a private-looking argument" bash -c "! BOOTSTRAP_DRY_RUN=1 '$here/bootstrap.sh' 'password123'"
out="$(BOOTSTRAP_DRY_RUN=1 "$here/bootstrap.sh" 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIexample me@laptop' 2>&1)"
check "a dry run opens only SSH, HTTP and HTTPS" bash -c "[ \$(grep -c '^+ ufw allow' <<<\"\$1\") = 4 ] && ! grep -q 'allow 5432\\|allow 6379\\|allow 8000' <<<\"\$1\"" _ "$out"
check "a dry run switches off password login" grep -q "no passwords" <<<"$out"

[ "$fails" -eq 0 ] && echo "all passed" || { echo "$fails failed"; exit 1; }
