# Decision 31: every push looks for known holes

**Decision:** GitHub checks four things on every push: the packages in our lock files, the finished images, the workflows themselves, and our own code. A hole that has a repair stops the change.

## The problem

Our [list of risks](../risks.md) said it openly: nobody looked for known holes automatically. When we looked for the first time, all four images had some. Most of them came from the operating system inside the image and not from our code.

## Options

- **For packages and images: Trivy, OSV-Scanner or Grype.** Trivy is the best known. But in March 2026, attackers took over its releases and its GitHub actions, and the scanner stole the passwords of those who ran it. OSV-Scanner is good with lock files and weaker with images. **Grype** does both with one command, so we chose it. It runs with a fixed version and gets no password.
- **For our own code: Semgrep or CodeQL.** Both are free here. **CodeQL** belongs to GitHub, knows all of our languages, and follows a text from outside through the whole program.
- **For the workflows: zizmor.** It is small, and it finds what others do not look at: a workflow that gives too many rights, or that runs the newest version of somebody else's code.

## What we changed

- **Our workflows name each action by its fingerprint**, and not by a version such as `v7`. Somebody who takes over an action can move a version to new code, but not a fingerprint.
- **The images load the newest repairs of their operating system** when they are built.
- **Only holes with a repair count.** If a check is red and nobody can do anything, people learn to ignore it.

## What it costs

- **A change can be red although nobody did anything wrong,** because a hole became known during the night. Then the repair comes first. That is the point of this check, but it can come at a bad moment.
- **A fixed fingerprint gets old.** Somebody has to renew it now and then.
- The check needs about five minutes on each push.

## What we left out

- **Automatic pull requests for each new version (Dependabot).** They would fill a project of one person with changes that nobody reads. The check says when there is a reason.
- **A signed list of everything inside our images (SBOM).** We do not hand out images. Everybody builds them from the source.

## When to choose differently

When others use our images, sign them and publish the list of their parts. With a team, switch on the automatic pull requests, so that the work is spread over the year.

## Sources

- [The attack on Trivy](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23), told by its makers
- CNCF, [How to protect the workflows of a project](https://www.cncf.io/blog/2026/05/04/securing-github-actions-ci-dependencies-recipe-card/)
- [OSV-Scanner and Grype compared](https://appsecsanta.com/sca-tools/osv-scanner-vs-grype)
- [zizmor](https://docs.zizmor.sh/), and [CodeQL](https://codeql.github.com/docs/)
