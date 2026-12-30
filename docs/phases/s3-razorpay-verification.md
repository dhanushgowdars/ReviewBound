# Stage 4: read-only Razorpay Test Mode verification (for separate authorization)

**Status: prepared, not authorized. No call has been made.** The owner authorizes this procedure separately, in writing, before anything here runs. Part of the [stage 4 task file](s3-behaviour-rules.md#6-decision-table-d-razorpay-test-mode-calls-proposed-none-made).
**Runs on:** the owner's computer, in PowerShell, by the owner. **Goal:** confirm that the three read-only calls in table D return the fields BR-1 and BR-4 need, before the rules are frozen.

## Rules

- **Test Mode only.** Live keys are never used. The key ID must start with `rzp_test_`, which the commands check first. (Razorpay's test key IDs use that prefix in practice; its API keys page does not state it, so the check is a guard, not proof.)
- **GET only.** Nothing is created, changed, captured or refunded by these commands. The one write is step 2, which the owner does by hand in Razorpay's Test Mode checkout, as any test payment.
- **Keys stay on the laptop.** They are typed into the PowerShell session, never into a file, chat, commit or screenshot.
- **Only kept fields are printed.** Contact, email, card last 4 and issuer are never printed or saved.
- On any error: stop and copy the error message, never the key.

## 1. Prerequisites

- [ ] The owner's written authorization of this procedure
- [ ] Owner or Admin access to the Razorpay Dashboard, switched to **Test Mode**
- [ ] A Test Mode key ID and key secret from the Dashboard's API keys page
- [ ] PowerShell 7 or Windows PowerShell 5.1

## 2. Make one test order with a failed and a successful attempt (by hand, Test Mode)

In Test Mode, create one order and pay it twice through Razorpay's test checkout: once with a test method that fails, then with one that succeeds. Razorpay lists its test cards and UPI IDs on its [test card page](https://razorpay.com/docs/payment-gateway/test-card-details/). Note the order ID (`order_…`) and the successful payment ID (`pay_…`).

## 3. Commands, in order

```powershell
# 3.1 Keys for this session only. Type them; they are not saved.
$env:RZP_TEST_KEY_ID = Read-Host "Test Mode key ID"
$secure = Read-Host "Test Mode key secret" -AsSecureString
$env:RZP_TEST_KEY_SECRET = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
if (-not $env:RZP_TEST_KEY_ID.StartsWith("rzp_test_")) { throw "Not a Test Mode key. Stop." }

$pair = "$($env:RZP_TEST_KEY_ID):$($env:RZP_TEST_KEY_SECRET)"
$headers = @{ Authorization = "Basic " + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes($pair)) }
$order = Read-Host "Test order ID (order_...)"
$payment = Read-Host "Successful test payment ID (pay_...)"

# 3.2 V-1: attempts on the order (BR-1)
$v1 = Invoke-RestMethod -Method Get -Headers $headers -Uri "https://api.razorpay.com/v1/orders/$order/payments"
$v1.items | Sort-Object created_at | Select-Object status, error_code, created_at | Format-Table
"V-1 attempts: $($v1.count), failed: $(@($v1.items | Where-Object status -eq 'failed').Count)"

# 3.3 V-2: the successful payment with card details (context only)
$v2 = Invoke-RestMethod -Method Get -Headers $headers -Uri "https://api.razorpay.com/v1/payments/$payment`?expand[]=card"
[pscustomobject]@{ network = $v2.card.network; type = $v2.card.type; international = $v2.international } | Format-Table

# 3.4 V-3: disputes in the last 180 days, first page only (BR-4)
$from = [DateTimeOffset]::UtcNow.AddDays(-180).ToUnixTimeSeconds()
$v3 = Invoke-RestMethod -Method Get -Headers $headers -Uri "https://api.razorpay.com/v1/disputes?from=$from&count=100&skip=0"
"V-3 entity: $($v3.entity), disputes on this page: $($v3.count)"

# 3.5 Clear the keys
Remove-Item Env:RZP_TEST_KEY_ID, Env:RZP_TEST_KEY_SECRET
Remove-Variable secure, pair, headers
```

## 4. Expected results

| Check | Pass |
|---|---|
| **3.1** | No "Not a Test Mode key" error |
| **V-1** | `V-1 attempts: 2, failed: 1`. The table shows one `failed` row with an `error_code`, then one `captured` or `authorized` row with an empty `error_code` |
| **V-2** | One row with a card network, a card type and `international` true or false |
| **V-3** | `V-3 entity: collection`. The count may be 0 in Test Mode |
| **V-4** | Not run here. After the read-only client is written, a CI test shows that a POST or any path outside table D is refused before a request is sent |

## 5. Report back

Paste only: which checks passed, the two counts from V-1, the V-3 count, and any error message. Never paste keys, IDs of real customers, contact details or full responses. Duet then records the result in the task file, and BR-1 can be frozen as active.
