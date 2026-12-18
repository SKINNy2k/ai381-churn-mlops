# Bad rollout and Git-revert demonstration

Run this only in the dedicated Lab 5 cluster and repository, never a shared or
production environment. It intentionally makes a new image unpullable, then
restores the known-good image through Git.

## Capture the healthy baseline

    git switch main
    git pull
    git log -1 --oneline
    kubectl -n ai381 get deployment churn-api -o jsonpath="{.spec.template.spec.containers[0].image}"
    kubectl -n ai381 get pods

Write down the current main commit and image tag for your recording.

## Propose the bad image

On a new branch, replace the Deployment image with a deliberately nonexistent
tag. Keep the registry path correct so the expected failure is ImagePullBackOff.

    git switch -c demo/bad-image

Edit only the image value in deploy/deployment.yaml and use a tag such as
lab5-does-not-exist. Then:

    git add deploy/deployment.yaml
    git commit -m "demo: use a nonexistent image tag"
    git push -u origin demo/bad-image
    gh pr create --base main --head demo/bad-image --title "Lab demo: bad image rollout" --body "Controlled Lab 5 demonstration of an unpullable image."

Wait for PR checks, review the exact image diff, and merge only in the
dedicated lab repository. Argo CD syncs the merged image change. The rolling
update has maxUnavailable: 0, so existing ready replicas should remain
available while the new pod cannot pull its image; verify rather than assume.

Observe the failure:

    kubectl -n ai381 get pods -w
    kubectl -n ai381 describe pods
    kubectl -n ai381 rollout status deployment/churn-api --timeout=90s
    kubectl -n ai381 get events --sort-by=.lastTimestamp

Capture the ImagePullBackOff event and failed rollout status. Do not claim
success if the event or rollout state differs.

## Revert through Git

Use the bad merge commit shown on main as <bad-merge-sha>:

    git switch main
    git pull
    git switch -c demo/revert-bad-image
    git revert <bad-merge-sha>
    git push -u origin demo/revert-bad-image
    gh pr create --base main --head demo/revert-bad-image --title "Revert bad image demo" --body "Restore the previous known-good image tag."

Wait for required CI checks and merge the revert PR under the same branch
protection rules. Argo CD observes the reverted manifest and restores the prior
image. Verify:

    kubectl -n ai381 rollout status deployment/churn-api --timeout=180s
    kubectl -n ai381 get deployment churn-api
    kubectl -n ai381 get pods
    kubectl -n argocd get application ai381-lab5

Record the restored image tag and actual healthy pod/Argo status. Avoid
kubectl rollout undo as the GitOps fix: Argo CD can restore the Git-declared
image, so the durable rollback must be a Git revert.
