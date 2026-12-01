# Visual snapshots

`screens.spec.ts` compares key screens (player join, staff login, `/design`, in ru and ky) with the
screenshots in `__screenshots__/`. They are taken in the `mcr.microsoft.com/playwright:v1.56.1-noble`
image only, here and in CI, so fonts and rendering match everywhere.

- Check: `make e2e-stack`, then `make visual`.
- After an intended visual change: `make visual-update`, look at every changed PNG, and commit them
  only after the owner has seen them (AGENTS.md, "Factory").
- When a CI run fails here, its `visual` artifact holds the differing screenshots and the ones the
  run took.
