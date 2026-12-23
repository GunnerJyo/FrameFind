# Security reporting

For the v0.1.x line, report vulnerabilities privately through GitHub Security Advisories for GunnerJyo/FrameFind when the repository and private reporting are enabled. Until then, contact the maintainer privately. Do not post exploits, personal photos, biometric templates, paths or local databases in public issues.

Include the affected build, platform, expected behaviour and reproduction steps using synthetic data. In particular, report original-file changes, network traffic from the app, unintended metadata retention and export review bypasses.

FrameFind trusts the installed application directory and OS user account. The index is unencrypted local biometric data. Use session-only mode on shared systems, protect account storage and handle exports as sensitive. Deleting the local database does not erase OS backups, filesystem history or remnants on disk. Scan only authorized local collections. Cloud-synced folders and network drives can trigger transfers by the operating system independently of FrameFind.
