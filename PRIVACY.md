# Privacy — SpellCheck with AI

Last updated: 2026-12-27. Describes version 3.1.8 and the documented local workflow.

The editor opens DOCX/TXT documents, optional PDF previews and imported XLSX review reports on the device. Local preferences, session/progress information, personal dictionaries and update backups may be stored under `~/Library/Application Support/AzeriSpellCheck`. These files can include document paths, text excerpts and corrections. Documents are saved where the user chooses; explicitly saving can overwrite a document. Keep a separate backup.

The application uses the network to check/download updates from GitHub (or a user-configured update repository) and to download selected language dictionaries from LibreOffice. Those services receive ordinary connection metadata such as the requesting IP address. The optional AI workflow is manual: the user chooses and sends a document or prompt to an external AI provider, then imports the result. SpellCheck does not itself upload the book to an AI API. The external provider's privacy terms and any costs apply.

The maintainer does not receive local dictionaries, books or review reports through the normal editing workflow. If you report a problem, share synthetic or redacted examples rather than confidential texts. You can remove local history/dictionaries by closing the app and managing its support folder; back up anything you wish to keep.

## Contact
For a privacy question, open a [GitHub issue](https://github.com/thematsur/spellcheck-with-ai/issues) requesting a private contact, without including private documents, identifiers, passwords, access tokens or other sensitive details. The GitHub platform and external services have their own privacy statements. This statement is not an assurance of compliance for every use or jurisdiction.
