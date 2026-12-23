# Write-up

## Approach

1. **Read.** Pull the text from each page and also draw the page as an image. Signatures, ticks, underlines
   and strike-outs never reach the text. Typed-in form boxes are merged first, or CO-05 looks blank.
2. **Ask twice.** The first reading gets text and images. The second gets images only, so it does not repeat
   OCR mistakes. The model also copies the contract sums, cost lines and signature lines as printed.
3. **Score.** The model is never asked how sure it is. The score comes from evidence (below).
4. **Check.** Plain code does the arithmetic and the cross-field rules. Any problem sets `needs_review`.
   Values are reported as written and never corrected.

The JSON holds only the fields asked for. Reasons for review go to stderr.

## What the confidence score means

| Evidence | Effect |
|---|---|
| Start | 0.55 |
| Both readings agree / differ | +0.25 / -0.25 |
| The value is found in the document text / should be there but is not / a scan makes it impossible to check | +0.15 / -0.20 / -0.15 |
| Amount only: the sums agree / disagree | +0.10 / -0.30 |

For a null, 0.10 is added instead of the second row, or 0.20 is taken off if a label with a value is visible.
For approval, the second row asks whether the status fits the signature lines, or the decision written in words. Below 0.70 goes to review.

**The weights are set by hand, not fitted.** Six documents are too few to fit them. The scores rank fields by risk.
They are not proven probabilities.

How I tested them:

- **Without a model** (`make stress`, `eval/stress.md`): I planted 259 errors in a correct reading. The score
  separated right from wrong with an AUROC of 0.99, and 2 planted errors got through unflagged. The first
  version let 15 through. I changed two things after seeing that, so this result is slightly flattering.
- **With real outputs** (`make eval`, `eval/results.md`), using `claude-sonnet-5-6`. In the first run, 80 of 90
  fields were right. Of the 10 wrong ones, 8 scored 0.40 or less and 2 scored 0.90 or more, and AUROC was 0.92. Nine came from
  one bug (see below). After the fix, 99 of 99 were right: 54 of 54 on the samples and 45 of 45 on my own texts.

**What this does not prove.** With no wrong fields left, the final run cannot show that low scores mean errors.
The first run and the stress test are the better evidence. The set is small, I looked at it while building, and
the answer key was drafted with the same AI assistant that helped write the code. Expect lower accuracy on new documents.

## What it finds in the samples

These problems are in the documents themselves:

- **CO-01:** the contract date (Nov 2025) is after the change order date (Apr 2025).
- **CO-02:** the new contract sum is wrong by $16,000. It says 643,655.00 and should be 659,655.00.
- **CO-06:** the cost breakdown adds up to $78,043, not $77,583. One signature line is blank, and the other
  is dated a day before the change order.

The final run flags all three documents, but for CO-06 it gave only the signature date. The first run also caught
the $460 gap. The model did not copy the cost lines the same way both times.

## What the first real run taught me

- An email describing a change order was thrown away, because one reading said it was "not a change order".
  Now both readings must say so, and the prompt says emails and notes count. I then added a new test letter
  (`text-05-rejected`) that the fix was not tuned on.
- In that run CO-01 gave the contractor as `requested_by`, while the answer key says null. The final run gave null.
  It is debatable, because the contractor did submit the attached proposal. I did not change the key.

## Judgement calls

- A project or bid number is not a contract number, so that field is null for CO-01, 02, 04 and 05.
- A form with a blank required signature is `pending`, even if an email says "you may proceed" (CO-06).
- CO-03 has a cover record dated 10 Oct and a form dated 14 Oct. I use the form.
- `requested_by` is often unclear. It is null unless someone is stated as requesting or ordering the change.
  The answer key accepts more than one answer for some documents.
- Time stated as unchanged gives 0. Time not mentioned gives null.

## Failure modes

- **Answers vary between runs.** The model is not fully repeatable. `requested_by` on CO-01, CO-04 and CO-06 and
  the CO-06 cost check changed between my two runs. The arithmetic only sees the numbers the model copies.
- **Both readings make the same mistake.** They come from the same model, so they are not fully independent.
  If the wrong value is also on the page, the score stays high. In the stress test these were the 75 days of
  one part of CO-04 (the total is 90) and the meeting date in CO-05.
- **Scans without usable text** go to review almost every time, because nothing can confirm the reading.
- **Handwriting and signatures** depend on the model. A signature in the wrong box can be misread.
- **Long files:** only 15 pages are sent as images. Longer files are flagged.
- **Several change orders in one file** are not split.
- **US dates are assumed** (month first).
- **Instructions hidden in a document:** the prompt tells the model to ignore them and one test document tries
  it, but this is not a guarantee.
- **Privacy:** the pages are sent to the LLM provider.

## With more time

Label 50 or more documents, fit the weights on part of them and test on the rest. Use a second, different
model for the second reading.

## Use of AI tools

Claude, an AI assistant, wrote most of the code and tests and drafted the answer key and this write-up. I ran it
on my own machine with my own API key. Claude also checked the answer key against the page images. No person has
independently checked it yet, so treat the accuracy figures as provisional.
