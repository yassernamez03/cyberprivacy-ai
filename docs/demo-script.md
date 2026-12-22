# Four-minute demonstration and recording plan

Use a clean browser profile and fictional samples. Close unrelated windows, suppress notifications, check microphone level, record at 1080p, and keep the local services running. Confirm the selected weights, both evaluation tabs and the installed model before going offline. Use a legible zoom and rehearse file selection. Do not display private paths, server logs or real samples.

| Time | Picture and action | Narration |
| --- | --- | --- |
| 0:00–0:35 | Show the scanner, local API status and Settings. | A user wants to ask a question without sharing their personal details. We detect and review sensitive spans locally. The server controls which version reaches the model. |
| 0:35–1:30 | Import samples/fr/avis.pdf. Scan, inspect scores and the rules. Confirm PERSON at [11,22). In high-recall mode reject the nested ADDRESS at [64,67) if shown. | The standard scan found all three entities. The more sensitive scan also proposed an address inside the identifier. Inspect these suggestions before deciding. |
| 1:30–2:15 | Accept the email, ID and name. Select Vérifier les masquages to save and run the residual check. Inspect both panes, review any alerts, approve and open the reconstructed PDF or TXT. | The regenerated text retains the day and time. An empty warning list cannot certify privacy. |
| 2:15–3:05 | Open chat. Use French and ask “Quel jour aura lieu la réunion ?” Use Aperçu de la requête to inspect the payload, then select Envoyer en local. Compare the citation to its excerpt. | Sending checks the question automatically. The preview contains approved masked text and a checked question. Show what the model actually returns, including refusal or blocking if that occurs. |
| 3:05–3:45 | Show test metrics, switch from B to hybrid and open prompt results. | B is more exact. Adding rules covers more sensitive characters and also increases overmasking. The structured prompt passed 15 of 20 cases and the concise one passed 13. The structured prompt supplied more grounded answers. |
| 3:45–4:00 | Clear the session and return to import. | Review remains necessary. The second check missed many residuals. Our evidence is limited to these synthetic examples. |

Record the complete sequence, trim to four minutes and play back the exported file once. Verify duration, narration, readability, absence of private information and that every claimed result is visible. This plan is separate from the slide talk. No video file is included.
