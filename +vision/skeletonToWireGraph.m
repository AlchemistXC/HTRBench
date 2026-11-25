function wireGraph = skeletonToWireGraph(wireMask, calibration, nonHeatingMask, options)
%SKELETONTOWIREGRAPH Trace ordered 8-connected chains and geometric lengths.
arguments
    wireMask
    calibration (1,1) model.CalibrationSpec
    nonHeatingMask = []
    options.minBranchPx (1,1) double = 0
    options.tolMM (1,1) double = 0.15
end
if isempty(nonHeatingMask), nonHeatingMask = false(size(wireMask)); end
if ~isequal(size(wireMask),size(nonHeatingMask))
    error('HTRBench:InvalidMask', 'Non-heating mask size must match wire mask.');
end
SK = bwskel(logical(wireMask), 'MinBranchLength', options.minBranchPx);
[row,col] = find(SK);
pixelCount = numel(row);
if pixelCount == 0
    wireGraph = model.WireGraph();
    return;
end
indexMap = zeros(size(SK),'uint32');
indexMap(sub2ind(size(SK),row,col)) = uint32(1:pixelCount);
directions = [0,1;1,0;1,1;1,-1];
sourceID = zeros(0,1);
targetID = zeros(0,1);
for direction = 1:size(directions,1)
    dRow = directions(direction,1);
    dCol = directions(direction,2);
    nextRow = row+dRow;
    nextCol = col+dCol;
    inside = nextRow >= 1 & nextRow <= size(SK,1) & ...
        nextCol >= 1 & nextCol <= size(SK,2);
    positions = find(inside);
    neighbourID = indexMap(sub2ind(size(SK),nextRow(positions),nextCol(positions)));
    keep = neighbourID > 0;
    positions = positions(keep);
    neighbourID = neighbourID(keep);
    if dRow ~= 0 && dCol ~= 0
        orthogonalA = indexMap(sub2ind(size(SK),row(positions),nextCol(positions)));
        orthogonalB = indexMap(sub2ind(size(SK),nextRow(positions),col(positions)));
        keep = orthogonalA == 0 & orthogonalB == 0;
        positions = positions(keep);
        neighbourID = neighbourID(keep);
    end
    sourceID = [sourceID;positions]; %#ok<AGROW>
    targetID = [targetID;double(neighbourID)]; %#ok<AGROW>
end
wireNetwork = graph(sourceID,targetID,[],pixelCount);
degrees = degree(wireNetwork);
components = conncomp(wireNetwork);
visited = sparse(pixelCount,pixelCount);
edges = struct('edgeID',{},'ptsMM',{},'lengthMM',{},'branchID',{},'isHeating',{});
startNodes = find(degrees ~= 2);
for index = 1:numel(startNodes)
    startNode = startNodes(index);
    adjacent = neighbors(wireNetwork,startNode);
    for j = 1:numel(adjacent)
        if visited(startNode,adjacent(j)), continue; end
        [chain,visited] = traceChain(wireNetwork,degrees,visited,startNode,adjacent(j));
        edges = appendEdge(edges,chain,row,col,calibration,nonHeatingMask,options.tolMM);
    end
end
for k = 1:numel(sourceID)
    if visited(sourceID(k),targetID(k)), continue; end
    [chain,visited] = traceChain(wireNetwork,degrees,visited,sourceID(k),targetID(k));
    edges = appendEdge(edges,chain,row,col,calibration,nonHeatingMask,options.tolMM);
end
wireGraph = model.WireGraph(edges, sum(degrees == 1), ...
    sum(degrees > 2), max(components));
end

function [chain,visited] = traceChain(network,degrees,visited,first,second)
chain = [first;second];
visited(first,second) = 1;
visited(second,first) = 1;
previous = first;
current = second;
while degrees(current) == 2
    adjacent = neighbors(network,current);
    next = adjacent(adjacent ~= previous);
    if isempty(next) || visited(current,next(1)), break; end
    next = next(1);
    chain(end+1,1) = next; %#ok<AGROW>
    visited(current,next) = 1;
    visited(next,current) = 1;
    previous = current;
    current = next;
end
end

function edges = appendEdge(edges,chain,row,col,calibration,nonHeatingMask,toleranceMM)
if numel(chain) < 2, return; end
pixels = [col(chain),row(chain)];
points = vision.pxToPhysicalMM(pixels,calibration);
closed = chain(1) == chain(end);
if closed && size(points,1) > 5
    openLoop = points(1:end-1,:);
    smoothed = (circshift(openLoop,2,1)+2*circshift(openLoop,1,1)+ ...
        3*openLoop+2*circshift(openLoop,-1,1)+circshift(openLoop,-2,1))/9;
    smoothed(end+1,:) = smoothed(1,:);
    [~,opposite] = max(vecnorm(smoothed-smoothed(1,:),2,2));
    firstHalf = simplify(smoothed(1:opposite,:),toleranceMM);
    secondHalf = simplify(smoothed(opposite:end,:),toleranceMM);
    polyline = [firstHalf;secondHalf(2:end,:)];
else
    smoothed = points;
    if size(points,1) > 4
        smoothed(2:end-1,:) = (points(1:end-2,:)+2*points(2:end-1,:)+ ...
            points(3:end,:))/4;
    end
    polyline = simplify(smoothed,toleranceMM);
end
if size(polyline,1) < 2, return; end
lengthMM = sum(vecnorm(diff(polyline),2,2));
inside = pixels(:,1) >= 1 & pixels(:,1) <= size(nonHeatingMask,2) & ...
    pixels(:,2) >= 1 & pixels(:,2) <= size(nonHeatingMask,1);
sampleIndex = sub2ind(size(nonHeatingMask),pixels(inside,2),pixels(inside,1));
isHeating = mean(double(nonHeatingMask(sampleIndex))) <= 0.5;
edges(end+1) = struct('edgeID',int32(numel(edges)+1), ...
    'ptsMM',polyline,'lengthMM',lengthMM,'branchID',int32(1), ...
    'isHeating',isHeating);
end

function simplified = simplify(points,toleranceMM)
if size(points,1) <= 2
    simplified = points;
elseif exist('reducepoly','file') == 2
    % reducepoly uses a dimensionless fraction of the point extent.
    extentMM = max(max(points,[],1)-min(points,[],1));
    normalizedTolerance = min(0.99,toleranceMM/max(extentMM,eps));
    simplified = reducepoly(points,normalizedTolerance);
else
    simplified = rdp(points,toleranceMM);
end
end

function reduced = rdp(points,toleranceMM)
if size(points,1) <= 2
    reduced = points;
    return;
end
first = points(1,:);
last = points(end,:);
delta = last-first;
if norm(delta) <= eps
    distances = vecnorm(points(2:end-1,:)-first,2,2);
else
    relative = points(2:end-1,:)-first;
    fraction = max(0,min(1,(relative*delta')/(delta*delta')));
    projected = first+fraction*delta;
    distances = vecnorm(points(2:end-1,:)-projected,2,2);
end
[maximum,position] = max(distances);
if maximum > toleranceMM
    pivot = position+1;
    left = rdp(points(1:pivot,:),toleranceMM);
    right = rdp(points(pivot:end,:),toleranceMM);
    reduced = [left;right(2:end,:)];
else
    reduced = [first;last];
end
end
