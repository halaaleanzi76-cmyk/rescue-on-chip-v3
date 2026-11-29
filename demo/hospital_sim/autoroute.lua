-- Simulated hospital PACS (Orthanc): forward every new angiography run to the Rescue-on-Chip node.
-- This is the standard Orthanc auto-routing pattern; a hospital would configure the same rule on its own PACS.
function OnStoredInstance(instanceId, tags, metadata, origin)
  if origin['RequestOrigin'] ~= 'Lua' and tags['Modality'] == 'XA' then
    print('Forwarding ' .. instanceId .. ' to RESCUE_NODE')
    SendToModality(instanceId, 'rescue')
  end
end
