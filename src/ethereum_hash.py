"""Keccak-256 for local event identity checks, with no provider or package dependency."""
MASK = (1 << 64)-1
ROTATION = (0,1,62,28,27,36,44,6,55,20,3,10,43,25,39,41,45,15,21,8,18,2,61,56,14)
ROUND = (0x1,0x8082,0x800000000000808a,0x8000000080008000,0x808b,0x80000001,
    0x8000000080008081,0x8000000000008009,0x8a,0x88,0x80008009,0x8000000a,
    0x8000808b,0x800000000000008b,0x8000000000008089,0x8000000000008003,
    0x8000000000008002,0x8000000000000080,0x800a,0x800000008000000a,
    0x8000000080008081,0x8000000000008080,0x80000001,0x8000000080008008)


def rotate(value,count):
    return ((value << count) | (value >> ((64-count) % 64))) & MASK


def keccak(data):
    padded = bytearray(data)
    padded.append(1)
    padded.extend(bytes((-len(padded)) % 136))
    padded[-1] |= 128
    state = [0]*25
    for start in range(0,len(padded),136):
        for lane in range(17):
            state[lane] ^= int.from_bytes(padded[start+8*lane:start+8*lane+8],'little')
        for constant in ROUND:
            columns = [state[x]^state[x+5]^state[x+10]^state[x+15]^state[x+20] for x in range(5)]
            theta = [columns[(x-1)%5]^rotate(columns[(x+1)%5],1) for x in range(5)]
            for index in range(25):
                state[index] ^= theta[index%5]
            moved = [0]*25
            for y in range(5):
                for x in range(5):
                    moved[y+5*((2*x+3*y)%5)] = rotate(state[x+5*y],ROTATION[x+5*y])
            state = [moved[x+5*y]^((~moved[(x+1)%5+5*y])&moved[(x+2)%5+5*y])
                for y in range(5) for x in range(5)]
            state[0] ^= constant
    return b''.join(value.to_bytes(8,'little') for value in state)[:32]
