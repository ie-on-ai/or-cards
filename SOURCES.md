# Sources and third-party terms

The cards build on public teaching material, papers, patents, benchmark data and open-source packages. This
repository does not copy their text, figures or data, apart from short attributed quotations and the published
parameter values a card uses to reproduce a method. Those stay under their owners' terms (see
[`CONTENT-LICENSE.md`](CONTENT-LICENSE.md)).

- **Teaching sources.** The sources section of each `summaries/<NN>.md` lists the material the card relies on: its
  address, the pages read and its licence as found, or "not stated". Several are NonCommercial (for example MIT
  OpenCourseWare, CC BY-NC-SA 4.0). They are linked as further reading only.
- **The example numbers** are invented for the cards. For cards 1, 2 and 21 this was checked against the cited sources;
  the record is [`provenance/2026-11-28-cards-1-2-10.md`](provenance/2026-11-28-cards-1-2-10.md).
- **Downloaded at run time, not included.** Card 23: the Haverly instance from MINLPLib (site licence CC BY 4.0 as
  found on 2026-12-11). Card 24: the PySCFabSim simulator (MIT, at a pinned commit) and the SMT2020 fab model (terms
  not stated, so it is fetched from its original address and not redistributed).
- **Card 25** reproduces the method of Geurtsen, Adan and Atan (Winter Simulation Conference 2022) and quotes a short
  passage from it. The paper's document licence permits private study and research use, so the paper is cited and
  linked, not copied.
- **The bumping-line kit** cites three US patents (read on Google Patents). They back only the kit's rules, such as
  which step must be repeated after a q-time is exceeded, not its numbers; see `kits/bumping-line/README.md`.
- **Packages.** Each example pins its Python packages in `requirements.txt`; the Rust examples use petgraph
  (`rust/Cargo.toml`). Packages keep their own licences and are not copied here.
