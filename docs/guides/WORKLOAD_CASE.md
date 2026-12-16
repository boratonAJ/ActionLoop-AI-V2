# A manager’s workload case

The manager has heard that some teams are struggling. The goal is to find evidence worth acting on, try a small change, and decide what to do after reviewing the results. Meridian Works, its teams and their results are fictional.

Open the prototype and sign in as **Analyst**. Open a private window or a separate browser profile for **Approver**. On **Dashboard**, select **2026-Q3** and choose **Reset filters**. Keep **Live AI** off for this walk-through. [Open the local prototype](http://localhost:8080/sign-in)

To try the click-through first, select **Ask ActionLoop about this** on **Engagement index**. Run **What should I investigate next?** or select **Edit** to change the question. Use **Next: Check data coverage**, then open the calculation details. Continue to the verification form and finish the review when ready. Select **Clear** beside the chart context before starting the organization-wide workload questions below.

## 1. Ask your own question

1. Type **“Do engagement and performance move together?”** into Ask ActionLoop. Performance can refer to several measures, so the assistant asks which outcome you mean.
2. Type **“Missing work is what I care about.”** Look for **Absenteeism** as the interpreted outcome. In **Calculated evidence**, check the reporting quarter, scope, number of eligible team-quarter pairs, method and limitations. An association here helps decide what to investigate. It leaves the cause open.
3. Type **“What about the previous quarter?”** The assistant carries forward the attendance question and changes the reporting quarter to **2026-Q2**. Ask **“And how did attendance change?”** to switch from the association to an attendance trend using the same quarter.

You can start with **“Do teams with lower engagement miss more work?”** if you have already chosen attendance. Try **“Which team should we check on first?”** to ask for a team to review. The assistant checks the current filters, so the scope matters as much as the wording.

## 2. Choose an action from the evidence

1. Type **“If we can help just one team in 2026-Q3, where should we start?”** Check the selected team and open **View evidence**. The answer shows the team’s engagement, attendance and survey coverage in the context of the review-priority score.
2. Type **“What could we try first?”** The assistant keeps the team in view and shows a pilot and an investigation-first alternative. Open **Why this answer?** to see the approved guidance and its supporting passage. Expand **Recommendation basis** to review why a pilot is suggested and what remains uncertain.
3. Expand **Verify & save insight** and explain what you checked. Then select **Review & create draft** and give it a unique title, such as **Shift review pilot case**, and an accountable owner. Keep the proposed historical dates for the fictional replay. Review the planned measure and safeguards before saving.

## 3. Approve and run the fictional pilot

Open the draft’s **Close the loop** card. It shows the next step for the signed-in account. Use **Copy handoff link** to open the same record in the Approver’s separate browser profile, even when several drafts have the same title.

1. Open **Interventions** and find your draft. Add an execution task, enter a decision reason and select **Submit for approval**.
2. In the **Approver** window, find the same title. Select **Begin review**, enter a reason that addresses the evidence and safeguards, then select **Approve proposal**.
3. Back in the **Analyst** window, select **Activate intervention**. Confirm the task, record a check-in, and record a concurrent event such as a scheduling change. Enter completion evidence and select **Confirm completed**.

If the Approver selects **Request revision**, the proposer or an administrator reads the review reason and edits the current draft. The proposer or an authorized coordinator records a reason, selects **Return to draft**, and submits the updated version. Open the handoff link again as Approver and begin a fresh review.

## 4. Evaluate and make the final decision

1. Select **Run planned evaluation**. Review baseline and follow-up, sample coverage, missing data and the scheduling change. From the intervention record, select **Ask ActionLoop about this evaluation** to open a question you can edit. You can also type **“Did the Shift review pilot case make a difference?”** using your actual pilot title. The assistant reads the recorded intervention and governed outcomes.
2. In the Approver window, open the same pilot and record **Adapt** with your rationale, for example “Refine the scheduling change and review adoption before extending the pilot.” If the evaluation withholds the estimate because of insufficient evidence, use **Inconclusive**.
3. Open **Action timeline**. It connects the verified insight, approval, launch, check-in, evaluation and final decision. [Detailed steps and control labels](../.legacy/PHASE_9_JUDGE_WALKTHROUGH.md)

The **Close the loop** card keeps the recorded disposition and observed team outcome together. **Impact & learning** links back to that decision. For a calculated evaluation, the Analyst can submit a lesson about what was tried, what changed, and what remains uncertain. A reviewer other than the lesson author approves the lesson for reuse. An inconclusive evaluation closes with its rationale and the reasons the comparison was withheld.

A question can also end with a verified finding. Use **Track this finding** after saving it to see any linked intervention. A measured outcome appears after the intervention is evaluated.
