# Bounded offline Go dependencies

The exact Go 1.27.5 source-admission profile allows two project-owned packages and one third-party import. The project keeps the upstream BSD-style license with its selected source. Staticcheck scores only SA4006 on the project packages.

The upstream module archive and go.mod match the official checksum database at the documented pseudo-version. Runtime staging allows exactly the selected source, its license, and its explicit vendor index. The existing runner supplies a pinned Go compiler and Staticcheck with networking and dependency downloads disabled.

- [Official archive](https://proxy.golang.org/golang.org/x/exp/@v/v0.0.0-20231110203233-9a3e6036ecaa.zip)
- [Official checksum record](https://sum.golang.org/lookup/golang.org/x/exp@v0.0.0-20231110203233-9a3e6036ecaa)
- Module checksum `h1:FRnLl4eNAQl8hwxVVC17teOw8kdjVDVAiFMtgUdTSRQ=`
- Module declaration checksum `h1:zk2irFbV9DP96SEBUUAy67IdHUaZuSnrz1n472HUCLE=`
