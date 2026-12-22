## 📦 Install

# scaffold:homebrew begin
With [Homebrew](https://brew.sh) on macOS or Linux:

```sh
brew install ostendorf-cloud/tap/scaffold
```

Without Homebrew, download the archive of your system.

# scaffold:homebrew end
Every [release](https://github.com/ostendorf-cloud/scaffold/releases) has one archive for each of darwin, linux and windows on amd64 and arm64, named `scaffold_<os>_<arch>.tar.gz` (`.zip` on Windows). Unpack it and put `scaffold` on your `PATH`.

To verify a download, take the archive, `scaffold_<version>_checksums.txt` and `scaffold_<version>_checksums.txt.sigstore.json` from the same release. You need `cosign` 3 or newer.

```sh
cosign verify-blob scaffold_<version>_checksums.txt \
  --bundle scaffold_<version>_checksums.txt.sigstore.json \
  --certificate-identity https://github.com/ostendorf-cloud/scaffold/.github/workflows/release.yaml@refs/heads/main \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
sha256sum --ignore-missing --check scaffold_<version>_checksums.txt
```

The first command proves that the release workflow of this repository made the checksums file. The second proves that your archive is one of the files it lists. The provenance of an archive is checked with the GitHub CLI:

```sh
gh attestation verify scaffold_linux_amd64.tar.gz --repo ostendorf-cloud/scaffold
```
