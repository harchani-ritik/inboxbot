# Note to Kelvin Home Appliances

**To:** Head of Customer Operations
**Re:** Auto-replies for the support inbox: first version

Thank you for sending the inbox and the ticket export. Here is what we built, what it found, and where we'd suggest a different plan for Monday.

## What we built

A tool that reads every email and does one of three things:

1. **Drafts a reply** when the answer is in your ticket data: visit dates, time slots, waiting for a part.
2. **Sends it to the right team** with a one-line reason: dispatch, refunds, escalations, safety, fraud prevention, accounts.
3. **Ignores it** when it's a sales pitch.

On the sample day it drafted **9** replies, routed **14** emails and ignored **1**. Your team approves each draft before it goes out. It handles English and Hinglish, and removes ID and phone numbers before anything is stored or sent to the AI model.

## Where we'd push back

**"Reply automatically to every email."** About a third of the emails can be answered safely from the data. The rest shouldn't get an automatic reply:

- a burning microwave (a safety issue),
- a technician asking for ₹500 in cash (possible fraud),
- a customer threatening the consumer forum about a ticket your system shows as closed,
- a customer who wrote three times about a visit that was due that morning.

An automatic reply to any of these would make things worse.

**"Live by Monday."** We'd go live Monday in **draft mode**: the AI writes, your team clicks send. Once a type of email is approved without edits consistently, we switch that type to send on its own.

**"Just send it all to the model."** The inbox contains an Aadhaar number and phone numbers. We mask them first; the model never needs them.

## Two gaps in the data

- **Nothing links a ticket to a customer.** Anyone who emails a ticket number would get that ticket's details. We need the customer's email or phone on each ticket before any reply is sent automatically.
- **The ticket export is a morning snapshot.** By afternoon it's out of date, so we don't answer for visits due the same day. A live connection to the field-service system fixes this.

## What we'd do next

1. Connect to your inbox or helpdesk so drafts appear where your team already works.
2. Connect to the live ticket system and add customer contact details to tickets.
3. Add refund and order data, so refund emails can be answered too.
4. Run one week in draft mode and measure how many drafts are sent unchanged.

## What we need from you

- Access to the helpdesk (or a test copy) and the field-service system.
- The list of teams and who owns each type of email.
- Your rules on refunds, installations of products bought elsewhere, and cancellations.

Happy to walk your team through it.
