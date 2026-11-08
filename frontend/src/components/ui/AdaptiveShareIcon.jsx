import { Share, Share2 } from 'lucide-react';
import PropTypes from 'prop-types';

import { isApplePlatform } from '../../utils/shareUtils';

/**
 * Renders the platform-appropriate share icon:
 * - Apple (iOS / iPadOS): Lucide Share (square with upward arrow, matching Apple's square.and.arrow.up SF Symbol)
 * - Android / Others: Lucide Share2 (connected network nodes, matching Android / Material share)
 */
const AdaptiveShareIcon = ({ className = '', ...props }) => {
  const isApple = isApplePlatform();
  const Icon = isApple ? Share : Share2;
  return <Icon className={className} {...props} />;
};

AdaptiveShareIcon.propTypes = {
  className: PropTypes.string,
};

export default AdaptiveShareIcon;
