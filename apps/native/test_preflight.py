"""Hostile preview config tests; run with native QA dependencies, not an SDK."""
import copy
import unittest

from preflight import APP_ID, EXPECTED_CSP, check_desktop_config, check_local_config


class NativePolicyCases(unittest.TestCase):
    def setUp(self):
        self.mobile = {"appId":APP_ID,"appName":"QuantAI Research","webDir":"web"}
        self.desktop = {"identifier":APP_ID,"build":{"frontendDist":"../web","devUrl":"http://localhost:3000"},
                        "app":{"windows":[],"security":{"csp":EXPECTED_CSP}},"bundle":{"active":False}}
        self.capabilities = {"permissions":[],"windows":["main"]}

    def test_local_baseline(self):
        check_local_config(self.mobile)
        check_local_config({**self.mobile,"packageClassList":[]},ios=True)
        check_desktop_config(self.desktop,self.capabilities)

    def test_remote_mobile_server_and_bridge_denied(self):
        for addition in ({"server":{"url":"https://example.invalid"}}, {"plugins":{"Camera":{}}}, {"allowNavigation":["*"]}):
            with self.subTest(addition=addition),self.assertRaises(ValueError):
                check_local_config({**self.mobile,**addition})
        with self.assertRaises(ValueError):
            check_local_config({**self.mobile,"packageClassList":["UnapprovedPlugin"]},ios=True)

    def test_desktop_network_and_bridge_denied(self):
        for csp in ("default-src *",EXPECTED_CSP.replace("connect-src 'self'","connect-src 'self' *"),None):
            config=copy.deepcopy(self.desktop)
            config["app"]["security"]["csp"]=csp
            with self.subTest(csp=csp),self.assertRaises(ValueError):
                check_desktop_config(config,self.capabilities)
        with self.assertRaises(ValueError):
            check_desktop_config(self.desktop,{"permissions":["core:default"],"windows":["main"]})
        with self.assertRaises(ValueError):
            check_desktop_config(self.desktop,{**self.capabilities,"remote":{"urls":["https://example.invalid"]}})

    def test_desktop_release_and_remote_source_denied(self):
        config=copy.deepcopy(self.desktop)
        config["bundle"]["active"]=True
        with self.assertRaises(ValueError):
            check_desktop_config(config,self.capabilities)
        config=copy.deepcopy(self.desktop)
        config["build"]["devUrl"]="https://example.invalid"
        with self.assertRaises(ValueError):
            check_desktop_config(config,self.capabilities)
        config=copy.deepcopy(self.desktop)
        config["plugins"]={"opener":{}}
        with self.assertRaises(ValueError):
            check_desktop_config(config,self.capabilities)
