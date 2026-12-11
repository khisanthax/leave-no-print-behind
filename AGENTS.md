# Leave No Print Behind

This directory is a standalone extension. Keep upstream checkouts, virtual environments, captures and simulator logs outside version control. Work on local software and disposable simulations only. A physical pilot, production installation, upstream contribution or public release requires the owner's approval.

The admission invariant is that an unapproved job has no virtual SD reader and cannot dispatch its first command. Each new file request needs its own decision. Camera failure, abandoned work, uncertain geometry and lost machine coordinates must hold the job. LNPB never positions a printer. The operator owns the physical inspection and existing end routine.

Maintain the upstream compatibility contract in docs/architecture.md, operator instructions in README.md and docs/operations.md, and the release evidence and remaining work in docs/validation.md. Record each review pass, its corrections and the tests run before declaring a candidate. Use the physical pilot protocol separately. Keep the vision worker out of Klipper's event loop.
