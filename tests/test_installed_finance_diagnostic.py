"""Only exact public synthetic option fixtures may disclose numeric diagnostics."""
from scripts.verify_installed_finance import PUBLIC_OPTION_FIXTURE_SHA256, fixed_option_diagnostic


def test_only_known_public_fixture_discloses_option_report():
    result={"native_report_sha256":"a"*64,"native_report":{"status":"conditional_synthetic"}}
    backend={"numpy":{"blas":{"name":"example","version":"1"}}}
    diagnostic=fixed_option_diagnostic("option-chain",PUBLIC_OPTION_FIXTURE_SHA256,result,backend)
    assert diagnostic=={"fixture_sha256":PUBLIC_OPTION_FIXTURE_SHA256,
                        "native_report_sha256":"a"*64,"backend":backend,
                        "synthetic_report":{"status":"conditional_synthetic"}}
    assert fixed_option_diagnostic("option-chain","0"*64,result,backend) is None
    assert fixed_option_diagnostic("horizon-risk",PUBLIC_OPTION_FIXTURE_SHA256,result,backend) is None
