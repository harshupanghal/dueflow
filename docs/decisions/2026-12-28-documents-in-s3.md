# Documents in Amazon S3

Asked for by the user on 2026-12-28. Until now uploaded documents were files on the server's own
disk: lost with the disk except for last night's backup, and tied to one server.

| Need | Chosen | Not chosen, and why |
|---|---|---|
| Talk to S3 | `boto3`, Amazon's own library: a new dependency (6 packages, about 30 MB more memory for each of the two processes, loaded only where a bucket is set) | Signing requests ourselves: security code to look after for one saved package. Mounting the bucket as a folder: another program on the server, and S3 does not behave like a disk |
| Access for the app | A role that opens only the documents, taken by the server for an hour at a time and handed over in a file, renewed every five minutes | The server's own role: it also reads every secret and the backups, and the app fetches links people give it. A permanent key: does not expire and could be stolen |
| Encryption | As before: the app encrypts each file before it leaves | S3's own encryption only: whoever can read the bucket could read the documents. S3 adds its own as well |
| Backup | S3 keeps a deleted document for 14 days, as long as the backups; a restore brings back what was deleted since | A full copy every night: pays for every document again each time |
| Where it is off | No `DOCUMENT_BUCKET`: a folder, as before (your computer, tests, Render) | S3 everywhere: tests and Render would need an AWS account |

Consequences:

- The names and the encryption did not change, so files move as they are and the database does not
  change. The first release with a bucket moves them and empties the server's folder.
- A version from before this does not know the bucket. To go back that far, copy the documents back
  first (`docs/deploy-aws.md`, "Documents").
- S3 can fail to answer. A file that could not be saved is refused as `not_stored`; one that could
  not be deleted is deleted by a sweep once a day.
- If access is not renewed for 20 minutes an alarm is mailed, 40 minutes before it runs out.
