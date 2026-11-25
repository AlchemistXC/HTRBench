function [mask, response] = extractWireClassical(imageData, options)
%EXTRACTWIRECLASSICAL Enhance thin wires using local Frangi/Hessian filters.
arguments
    imageData
    options.channel = "gray"
    options.flatfield (1,1) logical = false
    options.polarity = "dark"
    options.thicknessPxRange = 2:5
    options.structureSensitivity (1,1) double = 1
    options.binSensitivity (1,1) double = 0.55
    options.minAreaPx (1,1) double = 8
    options.closeRadiusPx (1,1) double = 1
    options.padMask = []
end
if isempty(imageData)
    error('HTRBench:InvalidImage', 'An image is required.');
end
channel = string(options.channel);
if ismatrix(imageData)
    source = im2double(imageData);
elseif size(imageData,3) == 3
    if ismember(channel, ["L","a","b"])
        lab = rgb2lab(imageData);
        index = ["L","a","b"] == channel;
        source = mat2gray(lab(:,:,index));
    elseif ismember(channel, ["R","G","B"])
        index = ["R","G","B"] == channel;
        source = im2double(imageData(:,:,index));
    else
        source = im2double(im2gray(imageData));
    end
else
    error('HTRBench:InvalidImage', 'Image must be grayscale or RGB.');
end
if options.flatfield
    source = imflatfield(source, max(5,round(min(size(source))/12)));
end
source = adapthisteq(mat2gray(source));
rangePx = options.thicknessPxRange;
validateattributes(rangePx, {'numeric'}, {'vector','integer','positive'});
response = fibermetric(source, rangePx, 'ObjectPolarity', char(options.polarity), ...
    'StructureSensitivity', options.structureSensitivity);
response = mat2gray(response);
if max(response(:)) <= 0
    mask = false(size(source));
    return;
end
mask = imbinarize(response, 'adaptive', 'Sensitivity', options.binSensitivity);
mask = mask & response > 0.08*max(response(:));
mask = bwareaopen(mask, round(options.minAreaPx));
if options.closeRadiusPx > 0
    mask = imclose(mask, strel('disk', round(options.closeRadiusPx)));
end
if ~isempty(options.padMask)
    if ~isequal(size(options.padMask),size(mask))
        error('HTRBench:InvalidMask', 'Pad mask size must match the image.');
    end
    mask = mask & logical(options.padMask);
end
end
