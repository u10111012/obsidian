Run the Obsidian archive script to move completed notes to the Archive folder.

Steps:
1. First run a dry-run to preview what will be archived:
   `python3 /sessions/nifty-admiring-hawking/mnt/my-notes/_scripts/archive-done-notes.py --dry-run`
2. Show the user the output and ask if they want to proceed with the actual archiving.
3. If confirmed, run without --dry-run:
   `python3 /sessions/nifty-admiring-hawking/mnt/my-notes/_scripts/archive-done-notes.py`
4. Report how many notes were archived and their new locations.

The script moves any .md file with `status: done` or `status: archived` in its frontmatter from anywhere in the vault into `40 - Archive/`, preserving the original subfolder structure.
