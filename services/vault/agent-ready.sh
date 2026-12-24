#!/bin/sh
# Healthy once every file exists
for file in $(sed -n 's/^ *destination *= "\(.*\)"/\1/p' /tmp/agent.hcl); do
    [ -f "$file" ] || exit 1
done
[ -n "$file" ]
