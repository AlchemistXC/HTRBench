function [mask, probability] = extractWireONNX(imageData, modelPath, threshold)
%EXTRACTWIREONNX Infer overlapping 512-pixel tiles with feathered fusion.
if nargin < 3, threshold = 0.5; end
if exist('importNetworkFromONNX','file') ~= 2 || ...
        ~license('test','Neural_Network_Toolbox')
    error('HTRBench:MissingToolbox', ...
        'Deep Learning Toolbox is required for local ONNX inference.');
end
if ~isfile(modelPath)
    error('HTRBench:MissingModel', 'ONNX model file was not found.');
end
network = importNetworkFromONNX(modelPath);
source = im2single(imageData);
if ismatrix(source), source = repmat(source,1,1,3); end
[heightPx,widthPx,~] = size(source);
tileSize = 512;
stride = 448;
padH = max(0,tileSize-heightPx);
padW = max(0,tileSize-widthPx);
source = padarray(source,[padH,padW],'replicate','post');
[paddedH,paddedW,~] = size(source);
yStarts = unique([1:stride:max(1,paddedH-tileSize+1), paddedH-tileSize+1]);
xStarts = unique([1:stride:max(1,paddedW-tileSize+1), paddedW-tileSize+1]);
sumProbability = zeros(paddedH,paddedW,'single');
sumWeight = zeros(paddedH,paddedW,'single');
ramp = single(min([1:tileSize;tileSize:-1:1],[],1));
ramp = min(1,ramp/64);
weight = max(0.02,ramp(:)*ramp(:)');
for y = yStarts
    for x = xStarts
        tile = source(y:y+tileSize-1,x:x+tileSize-1,:);
        prediction = predict(network, reshape(tile,tileSize,tileSize,3,1));
        if isa(prediction,'dlarray'), prediction = extractdata(prediction); end
        prediction = gather(prediction);
        prediction = squeeze(prediction);
        if ndims(prediction) == 3 && size(prediction,3) > 1
            prediction = prediction(:,:,end);
        end
        if ~isequal(size(prediction),[tileSize,tileSize])
            error('HTRBench:InvalidModel', 'ONNX model must output a 512x512 probability map.');
        end
        prediction = single(prediction);
        sumProbability(y:y+tileSize-1,x:x+tileSize-1) = ...
            sumProbability(y:y+tileSize-1,x:x+tileSize-1) + prediction.*weight;
        sumWeight(y:y+tileSize-1,x:x+tileSize-1) = ...
            sumWeight(y:y+tileSize-1,x:x+tileSize-1) + weight;
    end
end
probability = sumProbability(1:heightPx,1:widthPx) ./ ...
    sumWeight(1:heightPx,1:widthPx);
mask = probability >= threshold;
end
