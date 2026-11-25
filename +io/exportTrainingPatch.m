function count = exportTrainingPatch(item, outputFolder, patchSize)
%EXPORTTRAININGPATCH Export aligned RGB and corrected binary mask tiles.
if nargin < 3, patchSize = 512; end
validateattributes(patchSize, {'numeric'}, {'scalar','integer','positive'});
if isempty(item.rectifiedImage) || isempty(item.wireMask)
    error('HTRBench:MissingTrainingData', 'Rectified image and corrected mask are required.');
end
outputFolder = char(string(outputFolder));
if ~isfolder(outputFolder), mkdir(outputFolder); end
imageData = item.rectifiedImage;
mask = logical(item.wireMask);
if size(imageData,1) ~= size(mask,1) || size(imageData,2) ~= size(mask,2)
    error('HTRBench:InvalidMask', 'Image and mask sizes must match.');
end
count = 0;
for y = 1:patchSize:size(mask,1)
    for x = 1:patchSize:size(mask,2)
        yEnd = min(size(mask,1),y+patchSize-1);
        xEnd = min(size(mask,2),x+patchSize-1);
        patchImage = imageData(y:yEnd,x:xEnd,:);
        patchMask = uint8(mask(y:yEnd,x:xEnd))*255;
        if size(patchImage,1) < patchSize || size(patchImage,2) < patchSize
            pad = [patchSize-size(patchImage,1),patchSize-size(patchImage,2)];
            patchImage = padarray(patchImage,pad,0,'post');
            patchMask = padarray(patchMask,pad,0,'post');
        end
        count = count+1;
        label = sprintf('%04d',count);
        imwrite(patchImage,fullfile(outputFolder,['img_',label,'.png']));
        imwrite(patchMask,fullfile(outputFolder,['mask_',label,'.png']));
    end
end
end
