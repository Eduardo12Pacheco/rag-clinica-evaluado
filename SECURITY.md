# Security Policy

## Supported versions

The latest `0.1.x` release receives security fixes. This is a local-first
portfolio project; it does not operate a hosted service.

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability. Send a private report
through GitHub's "Report a vulnerability" flow on this repository, including:

- affected version and component;
- reproduction steps or a proof of concept;
- impact assessment, especially any data-classification or policy bypass.

You will receive an acknowledgement within a reasonable time. Please allow a
coordinated disclosure window before publishing details.

## Scope notes

- The application binds to `127.0.0.1` by default and is intended to run on a
  single trusted machine.
- All bundled clinic data is fictional and synthetic.
- Secrets must never be committed. The OpenAI key is read from
  `OPENAI_API_KEY` or a `0600` file inside the data directory and is never
  logged.
