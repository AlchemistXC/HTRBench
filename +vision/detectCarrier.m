function mask = detectCarrier(imageData)
%DETECTCARRIER Segment the largest fabric region without a shape prior.
if isempty(imageData) || ~(ismatrix(imageData) || size(imageData,3) == 3)
    error('HTRBench:InvalidImage', 'A grayscale or RGB photo is required.');
end
source = im2double(imageData);
if ismatrix(source), source = repmat(source,1,1,3); end
[heightPx,widthPx,~] = size(source);
if min(heightPx,widthPx) < 40
    error('HTRBench:CarrierNotFound', 'The photo is too small for carrier detection.');
end
borderPx = max(2,round(min(heightPx,widthPx)*0.03));
border = false(heightPx,widthPx);
border(1:borderPx,:) = true;
border(end-borderPx+1:end,:) = true;
border(:,1:borderPx) = true;
border(:,end-borderPx+1:end) = true;
background = zeros(1,3);
for channel = 1:3
    plane = source(:,:,channel);
    background(channel) = median(plane(border));
end
distance = zeros(heightPx,widthPx);
for channel = 1:3
    distance = distance + (source(:,:,channel)-background(channel)).^2;
end
distance = imgaussfilt(sqrt(distance/3),1.2);
borderDistance = distance(border);
deviation = median(abs(borderDistance-median(borderDistance)));
threshold = max(0.045,median(borderDistance)+4*deviation);
candidate = distance > threshold;
radiusPx = max(2,round(min(heightPx,widthPx)/100));
candidate = imclose(candidate,strel('disk',radiusPx));
candidate = imfill(candidate,'holes');
candidate = imopen(candidate, ...
    strel('disk',max(2,round(min(heightPx,widthPx)/50))));
components = bwconncomp(candidate);
if components.NumObjects == 0
    error('HTRBench:CarrierNotFound', 'No carrier region was found.');
end
areas = cellfun(@numel,components.PixelIdxList);
[largestArea,index] = max(areas);
fraction = largestArea/(heightPx*widthPx);
if fraction < 0.04 || fraction > 0.94
    error('HTRBench:CarrierNotFound', ...
        'Carrier area is implausible; use a contrasting background.');
end
mask = false(heightPx,widthPx);
mask(components.PixelIdxList{index}) = true;
rowCoverage = sum(mask,2);
columnCoverage = sum(mask,1);
coreRows = find(rowCoverage >= 0.12*max(rowCoverage));
coreColumns = find(columnCoverage >= 0.12*max(columnCoverage));
mask(1:coreRows(1)-1,:) = false;
mask(coreRows(end)+1:end,:) = false;
mask(:,1:coreColumns(1)-1) = false;
mask(:,coreColumns(end)+1:end) = false;
if nnz(mask & border)/nnz(border) > 0.35
    error('HTRBench:CarrierNotFound', ...
        'The carrier touches too much of the photo border.');
end
end
