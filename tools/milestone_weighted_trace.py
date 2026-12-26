"""Retain all raw financial state losslessly in packed u64 records within the output cap."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools')]
from product_acceptance import put


def prepare():
    original=ROOT/'assessments/milestone-weighted-lean/contracts'
    target=ROOT/'assessments/milestone-weighted-trace/contracts'
    for name in ('Asset.sol','Pool.sol'):
        put(target/name,(original/name).read_bytes())
    recorder=(original/'Recorder.sol').read_text()
    recorder=recorder.replace('event State(uint256 step, bool afterState, bytes32 state);',
        'event State(uint256 step, bool afterState, bytes state);')
    recorder=recorder.replace('emit State(0, false, keccak256(_snapshot()));','emit State(0, false, _packed(_snapshot()));')
    recorder=recorder.replace('emit State(step, false, keccak256(beforeState));','emit State(step, false, _packed(beforeState));')
    recorder=recorder.replace('emit State(step, true, keccak256(afterState));','emit State(step, true, _packed(afterState));')
    recorder=recorder.replace('        return audit.valid;','        emit Reconciliation(step, asset, abi.encode(audit));\n        return audit.valid;')
    anchor='    function _snapshot() private view returns (bytes memory) {'
    recorder=recorder.replace(anchor,'''    // Version byte, eight 20-byte identities, then 132 big-endian u64 values.
    // Every source value is checked before narrowing, preserving complete state.
    function _packed(bytes memory snapshot) private pure returns (bytes memory data) {
        (address p, address[7] memory accounts, uint256[] memory values) =
            abi.decode(snapshot,(address,address[7],uint256[]));
        require(values.length == 132,"packed width");
        data = abi.encodePacked(uint8(1),p);
        for (uint256 i; i < 7; ++i) data = bytes.concat(data,bytes20(accounts[i]));
        for (uint256 i; i < 132; ++i) {
            require(values[i] <= MAX,"packed u64");
            data = bytes.concat(data,bytes8(uint64(values[i])));
        }
    }

''' + anchor)
    recorder=recorder.replace('/// financial state, including both tokens\' seven balances and 49 allowances.',
        '/// financial state losslessly packed, including seven balances and 49 allowances per token.')
    recorder=recorder.replace('/// @notice Single-use raw observer. State events contain hashes of the full',
        '/// @notice Single-use raw observer. State events contain the full')
    put(target/'Recorder.sol',recorder.encode())
    return {'candidate':'milestone-weighted-trace','scalar_expectations_unchanged':True,
        'packed_state_bytes':1+8*20+132*8,'reconciliation_emitted':True}


if __name__=='__main__':
    import json
    print(json.dumps(prepare()))
