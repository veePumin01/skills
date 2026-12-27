# After a rebase, and a release

## A review after a rebase

Compare `git diff <base>..<head> | git patch-id --stable` before and after, each with its own
base: equal keeps the review; different needs `verify.py` again and one read of what changed, yours or a subagent's.

## A release or a hotfix

It passes the first stop, and a hotfix branches from production. While it deploys,
old and new run side by side: deploy first the side that works with both versions. When one merge deploys
both sides, make each work with the other's old version, or split the PR. It is done when you have
checked the live result, production is merged back into your base and the running lanes know.
