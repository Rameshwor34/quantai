import {RecoveryLinks,RouteState} from "@/components/RouteState";

export default function NotFound(){
  return <RouteState label="Navigation · 404" title="This research tool wasn't found" description="The link may have changed, or this address is not part of the current QuantAI release. Return to the research terminal or browse available tools in the navigation.">
    <RecoveryLinks/>
  </RouteState>;
}
