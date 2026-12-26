"""Keep the original large recorder and derive a smaller equivalent measurement candidate."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools')]
from product_acceptance import put


def prepare():
    original = ROOT / 'assessments/milestone-weighted/contracts'
    target = ROOT / 'assessments/milestone-weighted-lean/contracts'
    for name in ('Asset.sol','Pool.sol'):
        put(target / name,(original / name).read_bytes())
    recorder = (original / 'Recorder.sol').read_text()
    recorder = recorder.replace('event State(uint256 step, bool afterState, bytes state);',
        'event State(uint256 step, bool afterState, bytes32 state);')
    recorder = recorder.replace('emit State(0, false, _snapshot());','emit State(0, false, keccak256(_snapshot()));')
    recorder = recorder.replace('emit State(step, false, beforeState);','emit State(step, false, keccak256(beforeState));')
    recorder = recorder.replace('emit State(step, true, afterState);','emit State(step, true, keccak256(afterState));')
    # Complete financial snapshots still enter rejection hashes. Recording all 49
    # allowances for both tokens as bytes in every event exceeded the output cap.
    recorder = recorder.replace('        emit Reconciliation(step, asset, abi.encode(audit));\n','')
    start = recorder.index('    function _tokenState(')
    recorder = recorder[:start] + '''    function _snapshot() private view returns (bytes memory) {
        address[7] memory accounts = _accounts();
        uint256[] memory v = new uint256[](135);
        v[0] = pool.reserve(0); v[1] = pool.reserve(1);
        v[2] = pool.fees(0); v[3] = pool.fees(1); v[4] = pool.supply();
        v[5] = pool.shares(address(actorA)); v[6] = pool.shares(address(actorB));
        v[7] = pool.index(0); v[8] = pool.index(1);
        v[9] = pool.checkpoint(address(actorA),0); v[10] = pool.checkpoint(address(actorA),1);
        v[11] = pool.checkpoint(address(actorB),0); v[12] = pool.checkpoint(address(actorB),1);
        v[13] = pool.credit(address(actorA),0); v[14] = pool.credit(address(actorA),1);
        v[15] = pool.credit(address(actorB),0); v[16] = pool.credit(address(actorB),1);
        v[17] = pool.SCALE(); v[18] = x.totalSupply(); v[19] = y.totalSupply();
        uint256 n = 20;
        for (uint256 tokenIndex; tokenIndex < 2; ++tokenIndex) {
            Asset token = _asset(tokenIndex);
            for (uint256 i; i < 7; ++i) v[n++] = token.balanceOf(accounts[i]);
            for (uint256 i; i < 7; ++i) {
                for (uint256 j; j < 7; ++j) v[n++] = token.allowance(accounts[i],accounts[j]);
            }
        }
        require(n == 132,"snapshot width");
        return abi.encode(address(pool),accounts,v);
    }
}
'''
    recorder = recorder.replace('new uint256[](135)','new uint256[](132)')
    # This comment replaces the earlier full-event schema; all quantities are
    # still derived from actual state, and no financial expected value is added.
    begin = recorder.index('/// @notice Single-use')
    end = recorder.index('contract Recorder {',begin)
    recorder = recorder[:begin] + '''/// @notice Single-use raw observer. State events contain hashes of the full
/// financial state, including both tokens' seven balances and 49 allowances.
/// Expected quantities remain in the independent external reference. Rejected
/// operation hashes omit only recorder instrumentation counters.
''' + recorder[end:]
    put(target / 'Recorder.sol',recorder.encode())
    return {'candidate':'milestone-weighted-lean','original_preserved':True}


if __name__ == '__main__':
    import json
    print(json.dumps(prepare()))
