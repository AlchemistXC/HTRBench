function edgeLengthMM = edgeLengthInROI(wireGraph,roi)
%EDGELENGTHINROI Exact heating-edge arc length within a physical ROI.
roi.validate();
edgeLengthMM = zeros(numel(wireGraph.edges),1);
for edgeIndex = 1:numel(wireGraph.edges)
    edge = wireGraph.edges(edgeIndex);
    if ~edge.isHeating || edge.lengthMM <= 0, continue; end
    for segmentIndex = 1:size(edge.ptsMM,1)-1
        first = edge.ptsMM(segmentIndex,:);
        last = edge.ptsMM(segmentIndex+1,:);
        intervals = physics.clipSegmentToROI(first,last,roi);
        edgeLengthMM(edgeIndex) = edgeLengthMM(edgeIndex) + ...
            norm(last-first)*sum(intervals(:,2)-intervals(:,1));
    end
end
end
