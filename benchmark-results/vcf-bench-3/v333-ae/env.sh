# Shared settings for preflight.sh and run_v333_ae.sh. Sourced, not run.
C="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"

IMAGE_VERSION=3.3.3
IMAGE=ecrum19/vcf-rdfizer:3.3.3
DIGEST=sha256:d3b857819ecd2834016e26f383c3bc81185e7c1f0f985db3184f7da61890b558
TOOLDIR="$C/VCF-RDFizer"              # git clone of tag v3.3.3
TOOL_COMMIT=566524f62c4a429b59b0c5b011f0fc5e4884cf19   # the v3.3.3 tag commit (PR #38 merge)
TOOL="$TOOLDIR/vcf_rdfizer.py"
CORE_HARNESS="$C/harness-core"        # vcf-rdfizer-testing at 75828db, the 22 Sept campaign commit
CORE_HARNESS_COMMIT=75828db974a6be28814c950341134dd780b2304b
SCALE_HARNESS="$C/harness-scale"      # vcf-rdfizer-testing at 6f2239ff, the v3.3.1 rerun's commit
SCALE_HARNESS_COMMIT=6f2239ff7c527573e9ab221514eea71374089ddc
SITES_ONLY_SHA=6e872d6832b746f3ce93f87e72b7bbf7d0403db181de644433f071cef9399376

DATA="$C/vcf_data"                    # copied from vcf-bench-2's ~/vcf-rdfizer-testing/vcf_data
VENV="$C/venv"                        # host python with pyshacl 0.30.1 and rdflib, for 08
RESULTS="$C/results"                  # C, E and the complete-graph SHACL run
CORE_OUT="$C/core_outputs"            # A and B: the core benchmark's cells
CALIBRATION="$C/core_calibration"
SCALE_OUT="$C/scale_outputs"          # D: the retrieval cells
PROTECTED="$HOME/vcf-rdfizer-testing" # read, never written; inventoried before and after
SCALE_STORE="$PROTECTED/scale_store"  # D: the v3.1.0 graphs the reported retrieval queried (read only)

# The five core families behind A's 78 validation runs (00 records the environment), in
# September's order: vcf-bench-1's 09 11 12 13, then vcf-bench-2's 06.
CORE_FAMILIES="00 09 11 12 13 06"
# Sorted-triple sha256 of v3.1.0's (and v3.3.1's) conversion of HG005_GRCh38_r100000
BRIDGE_SHA=661578e703de66d6c7f5baa90bd2967ccfc4c23c8645519d4c22b2b2794194ed
