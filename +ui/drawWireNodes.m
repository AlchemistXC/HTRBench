function drawWireNodes(axisHandle, wireGraph, calibration)
%DRAWWIRENODES Mark unique edge endpoints and shared junctions.
nodes = zeros(0,2);
for k = 1:numel(wireGraph.edges)
    points = wireGraph.edges(k).ptsMM;
    if norm(points(1,:)-points(end,:)) > 1e-9
        nodes = [nodes;points(1,:);points(end,:)]; %#ok<AGROW>
    end
end
if isempty(nodes), return; end
[uniqueNodes,~,group] = unique(round(nodes*1000)/1000,'rows');
counts = accumarray(group,1);
pixels = vision.physicalMMToPx(uniqueNodes,calibration);
if any(counts == 1)
    endpoints = plot(axisHandle,pixels(counts==1,1),pixels(counts==1,2), ...
        'o','Color',[1,0.24,0.62],'MarkerSize',6,'LineWidth',1.2);
    endpoints.HitTest = 'off';
end
if any(counts > 1)
    junctions = plot(axisHandle,pixels(counts>1,1),pixels(counts>1,2), ...
        's','Color',[0.76,0.38,1],'MarkerSize',7,'LineWidth',1.2);
    junctions.HitTest = 'off';
end
end
