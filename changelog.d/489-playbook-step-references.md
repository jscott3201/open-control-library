---
section: Added
---
- The registry lint checks each reference from a card to a step of a playbook, and prints how many
  there are. A card quotes the step's title and the first words of the item, so a step that is moved
  or renamed fails every card that cites it (`SCHEMA.md`, C-16) (#489).
