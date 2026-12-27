# Third-party notices — SpellCheck with AI

## Original app code and documentation
MIT; see `LICENSE`. Third-party components and data keep their own licenses.

| Component | License/source | Distribution |
| --- | --- | --- |
| Python | [PSF license](https://docs.python.org/3/license.html) | Separate runtime, not bundled |
| Tcl/Tk | [Tcl/Tk license](https://www.tcl-lang.org/software/tcltk/license.html) | Separate runtime |
| Hunspell | [MPL 1.1 / GPL 2.0 / LGPL 2.1 alternatives](https://github.com/hunspell/hunspell/blob/master/license.hunspell) | Separately installed library accessed dynamically; consult upstream terms |
| Azerbaijani base dictionary (`az.aff`, `az.dic`) | [Mozilla Azerbaijan spellchecker](https://github.com/mozillaz/spellchecker), MPL 2.0; word list credited upstream to azerdict.com | Included unchanged, with the license in `dictionaries/LICENSE-az.txt` in the complete source ZIP and source notice |
| English base dictionary (`en_US.aff`, `en_US.dic`) | Accompanying license and notices in `dictionaries/LICENSE-en_US.txt` in the complete source ZIP (SCOWL and related word lists) | Included with that license file |
| PDFium / pypdfium2 (optional) | [Upstream license and dependent library notices](https://github.com/pypdfium2-team/pypdfium2#licensing) | Separately installed; no copy embedded in this source tree |
| Pillow (optional) | [MIT-CMU and included third-party notices](https://github.com/python-pillow/Pillow/blob/main/LICENSE) | Separate installation |
| pypdf (optional) | [BSD-3-Clause](https://github.com/py-pdf/pypdf/blob/main/LICENSE) | Separate installation |
| macOS CoreGraphics/ImageIO | Apple's system frameworks | Part of macOS, not redistributed |

The Azerbaijani base files match the upstream Git blobs `48394eb65163e5a50b60fca163eff6929681e259` and `8ebac7903815ed6a5e2352f8579d3a57a7c0f48e` respectively. Source and its license: <https://github.com/mozillaz/spellchecker/tree/master/dictionaries> and <https://github.com/mozillaz/spellchecker/blob/master/LICENSE>.

Other language dictionaries can be installed independently by the user. Each dictionary has its own provenance and license; the fact that it is available through LibreOffice does not make all dictionaries subject to the same license. See <https://github.com/LibreOffice/dictionaries>. Do not redistribute an installed copy until its license and notices have been verified. The previous privately supplied Azerbaijani supplemental word lists are not included in the public source or new clean build, pending verification of redistribution rights. Existing user-supplied or personal dictionaries remain local; they are not licensed by this project.

Version 3.1.8 does not import PyMuPDF. Earlier versions included optional support for PyMuPDF and are not covered by the MIT grant for this revised code; see the separately licensed v3.1.7 source in the complete source ZIP (`legacy/v3.1.7/`).
