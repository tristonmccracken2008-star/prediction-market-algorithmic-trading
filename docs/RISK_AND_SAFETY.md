# Risk management and safety

The guiding rule was that a missed trade costs little, while an unknown position can cost a lot. Every uncertain state stops trading.

## Controls

| Control | Behaviour |
|---|---|
| Pre-trade gate | Checks size, exposure, daily loss, cash, data age and market state; reports every failing rule |
| Worst-case accounting | Open positions and new orders are assumed to lose everything |
| Single-use approval | Bound to one exact order and valid for a fraction of a second |
| Signed limits | Set by the owner with a cryptographic signature; the software cannot change them |
| Kill switch | A file on disk, so it survives a restart; only a person clears it |
| Exact reconciliation | Cash and positions must match the exchange to the cent |
| Host guard | Detects sleep, stalls and clock changes, then requires reconciliation |
| One entry per market | Prevents repeated orders on the same signal |

The limits in this repository are illustrative.

## When the exchange does not answer

A timeout after sending an order is the most dangerous normal event. The order may have been executed.

```mermaid
stateDiagram-v2
    [*] --> Written: approved and flushed to disk
    Written --> Executed: answer received
    Written --> Rejected: exchange refuses
    Written --> InDoubt: no answer, or a crash
    InDoubt --> Executed: exchange shows the order
    InDoubt --> NotExecuted: exchange proves it never arrived
    InDoubt --> InDoubt: no evidence, so trading stays blocked
```

- An order in doubt is never sent again.
- Time passing does not resolve it. Only evidence from the exchange does.
- Nothing else is sent until it is resolved.

[`01_crash_recovery`](../examples/01_crash_recovery.py) runs this case.

## Testing the failure paths

- **Crash tests.** The development engine and the production order logic were stopped at every disk-write boundary, 612 times in total. Both recovered to the same states.
- **Parity tests.** The rewritten order logic gave the same decisions as production in all 135 comparison scenarios.
- **In this repository.** [`test_execution.py`](../tests/test_execution.py) stops the process before and after each journal write and the request. [`test_journal.py`](../tests/test_journal.py) cuts the last record at every byte.

The byte-by-byte test found a real edge case while this repository was being prepared: a record that was complete except for its final newline was treated as torn, and the journal then refused to load. The version here handles it.

## An incident

In October a settlement was recorded in a way that did not match the exchange. Reconciliation detected the difference and stopped trading. The repair added a new record that named and explained the error; the original record was not edited. The episode showed that stopping is only half of the design. A safe, documented way to *resume* is needed too.
