#!/bin/sh
# Doctor check: does the city use a storage layout these packs support?
# Exit 0 = OK, 1 = warning, 2 = error. The first line is the message, the
# rest are details.
#
# gc runs this in every city that imports the house pack, so it tells whoever
# upgrades gc or creates a city what they need to know. CONTRIBUTING.md,
# "Known gap: split storage", lists what is left to support split storage.
# Remove this check once the packs do.

city="${GC_CITY:-${GC_CITY_PATH:-$PWD}}"
guide="https://github.com/rileywhite/riley-gc-packs/blob/main/CONTRIBUTING.md#known-gap-split-storage"

# Exits non-zero on a split city that has not migrated yet, so read the text.
layout="$(gc storage status --city "$city" 2>/dev/null | sed -n 's/^\[storage\] configured: *//p')"
version="$(gc version 2>/dev/null | sed -n 's/^v\{0,1\}\([0-9][0-9]*\.[0-9][0-9]*\).*/\1/p' | head -n 1)"
major="${version%%.*}"
minor="${version#*.}"

case "$layout" in
true)
    echo "this city uses split storage, which the house pack does not fully support"
    echo "gc refuses 'gc bd kv set' here, so auto-merge, hold-new-work and checks-paused cannot be changed."
    echo "The orders that read builds are untested on split storage."
    echo "What is left to do: $guide"
    exit 1
    ;;
false) ;;
*)
    echo "cannot tell which storage layout this city uses"
    echo "'gc storage status' did not say. These packs need single storage: $guide"
    exit 1
    ;;
esac

if [ -n "$version" ] && { [ "$major" -gt 1 ] || [ "$minor" -gt 6 ]; }; then
    echo "single storage on gc $version, which these packs have not been checked with"
    echo "A gc release after 1.6 may need split storage before some cities can start. Read its release notes."
    echo "What the packs need first: $guide"
    exit 1
fi

echo "single storage; before you upgrade gc past 1.6, read $guide"
