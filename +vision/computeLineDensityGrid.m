function gridData = computeLineDensityGrid(wireGraph, calibration, cellSizeMM, edgePowerW)
%COMPUTELINEDENSITYGRID Rasterize vector edges to a physical millimetre grid.
if nargin < 3 || isempty(cellSizeMM), cellSizeMM = 1; end
if nargin < 4, edgePowerW = zeros(1,numel(wireGraph.edges)); end
validateattributes(cellSizeMM, {'numeric'}, {'scalar','positive','finite'});
if numel(edgePowerW) ~= numel(wireGraph.edges)
    error('HTRBench:InvalidPower', 'Edge power vector must match graph edges.');
end
imageSizePx = calibration.rectifiedSizePx;
if any(~isfinite(imageSizePx))
    imageSizePx = [calibration.widthMM,calibration.heightMM]*calibration.pxPerMm;
end
corners = vision.pxToPhysicalMM([0,0; ...
    imageSizePx(1),0;imageSizePx;0,imageSizePx(2)],calibration);
xMin = floor(min(corners(:,1))/cellSizeMM)*cellSizeMM;
xMax = ceil(max(corners(:,1))/cellSizeMM)*cellSizeMM;
yMin = floor(min(corners(:,2))/cellSizeMM)*cellSizeMM;
yMax = ceil(max(corners(:,2))/cellSizeMM)*cellSizeMM;
xMM = xMin+cellSizeMM/2:cellSizeMM:xMax-cellSizeMM/2;
yMM = yMin+cellSizeMM/2:cellSizeMM:yMax-cellSizeMM/2;
lineLengthMM = zeros(numel(yMM),numel(xMM));
heatSourceW = zeros(size(lineLengthMM));
for edgeIndex = 1:numel(wireGraph.edges)
    edge = wireGraph.edges(edgeIndex);
    if ~edge.isHeating || edge.lengthMM <= 0, continue; end
    powerPerMM = edgePowerW(edgeIndex)/edge.lengthMM;
    for k = 1:size(edge.ptsMM,1)-1
        a = edge.ptsMM(k,:);
        b = edge.ptsMM(k+1,:);
        segmentMM = norm(b-a);
        count = max(1,ceil(segmentMM/(cellSizeMM/2)));
        fractions = ((1:count)-0.5)'/count;
        midpoints = a+fractions*(b-a);
        xIndex = floor((midpoints(:,1)-xMin)/cellSizeMM)+1;
        yIndex = floor((midpoints(:,2)-yMin)/cellSizeMM)+1;
        valid = xIndex >= 1 & xIndex <= numel(xMM) & ...
            yIndex >= 1 & yIndex <= numel(yMM);
        indices = sub2ind(size(lineLengthMM),yIndex(valid),xIndex(valid));
        contribution = accumarray(indices,repmat(segmentMM/count,nnz(valid),1), ...
            [numel(lineLengthMM),1]);
        lineLengthMM = lineLengthMM+reshape(contribution,size(lineLengthMM));
        heatSourceW = heatSourceW+reshape(contribution,size(lineLengthMM))*powerPerMM;
    end
end
gridData = struct('xMM',xMM,'yMM',yMM,'cellSizeMM',cellSizeMM, ...
    'lineLengthMM',lineLengthMM,'heatSourceW',heatSourceW);
end
